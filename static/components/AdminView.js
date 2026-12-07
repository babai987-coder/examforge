/* Admin Console — Users Telemetry & Session Control, Hosting & Backups, Storage, and Security Log */

const AdminView = {
  template: `
    <not-found-view v-if="!store.user || !store.user.is_admin" />
    <div v-else-if="!store.adminPin.unlocked" id="adminLockedGate" class="ef-card text-center py-5">
      <i class="bi bi-lock-fill fs-1 text-warning mb-3 d-block" aria-hidden="true"></i>
      <h1 class="h3 mb-2">Admin Console Locked</h1>
      <p class="text-muted small mb-4">
        Enter your Admin PIN to access user management, hosting controls, backups, and security logs.
      </p>
      <div class="d-flex justify-content-center gap-2">
        <button type="button" id="adminUnlockTriggerBtn" class="btn btn-ef-primary" @click="unlockAdminPanel">
          <i class="bi bi-unlock-fill me-1" aria-hidden="true"></i>Unlock with Admin PIN
        </button>
        <router-link to="/" class="btn btn-outline-secondary">Dashboard</router-link>
      </div>
    </div>
    <div v-else>
      <div id="adminUnlockedBar" class="ef-card border-success py-2 px-3 small d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
        <div class="d-flex align-items-center gap-2">
          <i class="bi bi-unlock-fill text-success" aria-hidden="true"></i>
          <strong>Unlocked for {{ unlockedMmSs }}</strong>
          <span class="text-muted">(15m idle / 60m max)</span>
        </div>
        <button type="button" id="adminLockNowBtn" class="btn btn-danger btn-sm py-0 px-2" @click="lockAdminNow">
          <i class="bi bi-lock-fill me-1" aria-hidden="true"></i>Lock now
        </button>
      </div>

      <ef-page-header
        title="Admin Console"
        description="Manage users, sessions, invite codes, PythonAnywhere hosting reminders, full backups, server storage, and security logs."
        help-tip="All actions require Admin PIN unlock and auto-lock after 15 minutes of inactivity. Student My Arena data stays strictly private."
      >
        <template #actions>
          <router-link to="/settings" class="btn btn-outline-secondary btn-sm ef-touch-target">
            <i class="bi bi-sliders me-1" aria-hidden="true"></i>Back to Settings
          </router-link>
        </template>
      </ef-page-header>

      <!-- Accessible Tabs -->
      <div class="btn-group mb-4 flex-wrap" role="tablist" aria-label="Admin sections">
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
        <button
          id="adminTabSecurity"
          type="button"
          role="tab"
          :aria-selected="activeTab === 'security'"
          class="btn btn-sm"
          :class="activeTab === 'security' ? 'btn-ef-primary' : 'btn-outline-secondary'"
          @click="activeTab = 'security'; loadSecurityLogs()"
        >
          <i class="bi bi-shield-check me-1" aria-hidden="true"></i>Security log
        </button>
      </div>

      <!-- TAB 1: USERS -->
      <div v-if="activeTab === 'users'" role="tabpanel" aria-labelledby="adminTabUsers">
        <!-- Summary Strip -->
        <div id="adminUsersSummary" class="row g-2 mb-3">
          <div class="col-6 col-md-3">
            <div class="ef-summary-card">
              <div class="small text-muted">Total users</div>
              <div class="fs-4 fw-bold ef-mono">{{ usersSummary.total_users }}</div>
            </div>
          </div>
          <div class="col-6 col-md-3">
            <div class="ef-summary-card">
              <div class="small text-muted d-flex align-items-center gap-2">
                <span class="ef-online-dot" aria-hidden="true"></span>
                <span>Online now</span>
              </div>
              <div class="fs-4 fw-bold ef-mono">{{ usersSummary.online_now }}</div>
            </div>
          </div>
          <div class="col-6 col-md-3">
            <div class="ef-summary-card">
              <div class="small text-muted">Active this week</div>
              <div class="fs-4 fw-bold ef-mono">{{ usersSummary.active_this_week }}</div>
            </div>
          </div>
          <div class="col-6 col-md-3">
            <div class="ef-summary-card">
              <div class="small text-muted">Disabled</div>
              <div class="fs-4 fw-bold ef-mono">{{ usersSummary.disabled }}</div>
            </div>
          </div>
        </div>

        <div class="ef-card mb-4">
          <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
            <h2 class="h5 mb-0">Invite Code &amp; Accounts</h2>
            <div class="d-flex flex-wrap gap-2">
              <button type="button" id="adminUsersExportBtn" class="btn btn-sm btn-outline-secondary" @click="downloadAdminAsset('/api/admin/users/export.csv', 'examforge-users.csv')">
                <i class="bi bi-filetype-csv me-1" aria-hidden="true"></i>Export CSV
              </button>
              <button type="button" class="btn btn-sm btn-outline-primary" @click="regenInvite">
                <i class="bi bi-arrow-repeat me-1" aria-hidden="true"></i>Regenerate Invite Code
              </button>
            </div>
          </div>

          <div class="alert alert-info py-2 small d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2">
            <span><strong>Active Invite Code:</strong> <code class="fs-6 ms-1">{{ inviteCode }}</code></span>
            <span>Required for new user sign-ups.</span>
          </div>

          <div id="adminPasswordPolicyNote" class="alert alert-secondary py-2 small mb-3">
            <i class="bi bi-key me-1" aria-hidden="true"></i>
            Passwords are stored as one-way hashes and cannot be viewed by anyone, including the admin. Use Reset password to give a temporary one.
          </div>

          <!-- Search, Status Filter & Sort -->
          <div id="adminUsersToolbar" class="row g-2 align-items-end mb-3">
            <div class="col-md-5">
              <label for="adminUsersSearch" class="form-label small fw-semibold mb-1">Search username</label>
              <input
                id="adminUsersSearch"
                type="search"
                class="form-control form-control-sm"
                v-model="userFilters.search"
                @input="onUserFilterInput"
                placeholder="Search by username..."
              />
            </div>
            <div class="col-6 col-md-3">
              <label for="adminUsersStatus" class="form-label small fw-semibold mb-1">Status filter</label>
              <select id="adminUsersStatus" class="form-select form-select-sm" v-model="userFilters.status" @change="loadUsers()">
                <option value="">All statuses</option>
                <option value="online">Online now</option>
                <option value="active">Active</option>
                <option value="disabled">Disabled</option>
                <option value="admin">Admins</option>
              </select>
            </div>
            <div class="col-6 col-md-4">
              <label for="adminUsersSort" class="form-label small fw-semibold mb-1">Sort by</label>
              <select id="adminUsersSort" class="form-select form-select-sm" v-model="userFilters.sort" @change="loadUsers()">
                <option value="last_seen_desc">Last seen (newest)</option>
                <option value="last_login_desc">Last login (newest)</option>
                <option value="username_asc">Username (A–Z)</option>
                <option value="tests_desc">Tests taken (high–low)</option>
                <option value="storage_desc">Storage (high–low)</option>
                <option value="created_desc">Newest created</option>
              </select>
            </div>
          </div>

          <!-- Desktop Table -->
          <div class="table-responsive d-none d-md-block" tabindex="0" role="region" aria-label="User accounts table">
            <table class="table table-sm align-middle mb-0 small">
              <thead>
                <tr>
                  <th>Username</th>
                  <th>Role</th>
                  <th>Status</th>
                  <th>Last login</th>
                  <th>Last seen</th>
                  <th>Tests taken</th>
                  <th>Last test</th>
                  <th>Storage</th>
                  <th class="text-end">Actions</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="u in users"
                  :key="u.id"
                  class="ef-user-row"
                  @click="onUserRowClick($event, u.id)"
                >
                  <td class="fw-medium">
                    {{ u.username }}
                    <span v-if="u.id === store.user?.id" class="badge bg-body-secondary text-body border ms-1">You</span>
                    <span v-if="u.must_change_password" class="badge ef-badge-warn ms-1">Temp PW</span>
                  </td>
                  <td>
                    <span class="badge" :class="u.is_admin ? 'ef-badge-accent' : 'bg-body-secondary text-body border'">
                      {{ u.is_admin ? 'Admin' : 'User' }}
                    </span>
                  </td>
                  <td>
                    <span v-if="u.online" class="badge ef-badge-ok d-inline-flex align-items-center gap-1">
                      <span class="ef-online-dot" aria-hidden="true"></span>
                      <span>Online</span>
                    </span>
                    <span v-else class="badge" :class="u.active ? 'ef-badge-ok' : 'bg-secondary'">
                      {{ u.active ? 'Active' : 'Disabled' }}
                    </span>
                  </td>
                  <td class="ef-mono">{{ formatShortDt(u.last_login_at) }}</td>
                  <td class="ef-mono">{{ formatShortDt(u.last_seen_at) }}</td>
                  <td class="ef-mono">{{ u.tests_taken }}</td>
                  <td>
                    <span v-if="u.last_test">{{ u.last_test.title }} ({{ formatShortDt(u.last_test.at) }})</span>
                    <span v-else class="text-muted">None</span>
                  </td>
                  <td class="ef-mono">{{ formatUserMb(u) }} MB</td>
                  <td class="text-end">
                    <button
                      type="button"
                      class="btn btn-outline-primary btn-sm py-0 px-2"
                      :aria-label="'View details for ' + u.username"
                      @click.stop="openUserDrawer(u.id)"
                    >View</button>
                  </td>
                </tr>
                <tr v-if="users.length === 0">
                  <td colspan="9" class="text-center text-muted py-3">No matching users found.</td>
                </tr>
              </tbody>
            </table>
          </div>

          <!-- Mobile Cards (390x844) -->
          <div id="adminUsersMobileCards" class="d-md-none d-flex flex-column gap-2">
            <div v-for="u in users" :key="'m-' + u.id" class="ef-mini-goal-card">
              <div class="d-flex justify-content-between align-items-start gap-2 mb-2">
                <div>
                  <div class="fw-semibold">
                    {{ u.username }}
                    <span v-if="u.is_admin" class="badge ef-badge-accent ms-1">Admin</span>
                  </div>
                  <div class="mt-1 d-flex flex-wrap gap-1">
                    <span v-if="u.online" class="badge ef-badge-ok d-inline-flex align-items-center gap-1">
                      <span class="ef-online-dot" aria-hidden="true"></span>
                      <span>Online</span>
                    </span>
                    <span v-else class="badge" :class="u.active ? 'ef-badge-ok' : 'bg-secondary'">
                      {{ u.active ? 'Active' : 'Disabled' }}
                    </span>
                    <span v-if="u.must_change_password" class="badge ef-badge-warn">Temp PW</span>
                  </div>
                </div>
                <button
                  type="button"
                  class="btn btn-outline-primary btn-sm"
                  :aria-label="'View details for ' + u.username"
                  @click="openUserDrawer(u.id)"
                >View</button>
              </div>
              <div class="row g-1 small text-muted">
                <div class="col-6">Last login: <span class="ef-mono text-body">{{ formatShortDt(u.last_login_at) }}</span></div>
                <div class="col-6">Last seen: <span class="ef-mono text-body">{{ formatShortDt(u.last_seen_at) }}</span></div>
                <div class="col-6">Tests taken: <span class="ef-mono text-body">{{ u.tests_taken }}</span></div>
                <div class="col-6">Storage: <span class="ef-mono text-body">{{ formatUserMb(u) }} MB</span></div>
                <div class="col-12">
                  Last test: <span class="text-body">{{ u.last_test ? u.last_test.title + ' (' + formatShortDt(u.last_test.at) + ')' : 'None' }}</span>
                </div>
              </div>
            </div>
            <p v-if="users.length === 0" class="text-center text-muted small py-3 mb-0">No matching users found.</p>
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
                <button type="button" class="btn btn-outline-secondary btn-sm" @click="downloadAdminAsset('/api/admin/hosting/calendar.ics', 'examforge-hosting.ics')">
                  <i class="bi bi-calendar-plus me-1" aria-hidden="true"></i>Add to calendar (.ics)
                </button>
                <button type="button" class="btn btn-outline-secondary btn-sm" @click="downloadAdminAsset('/api/admin/backup/full', 'examforge-full-backup.zip', true)">
                  <i class="bi bi-cloud-download me-1" aria-hidden="true"></i>Download full backup (ZIP)
                </button>
                <button type="button" class="btn btn-outline-secondary btn-sm" @click="downloadAdminAsset('/api/admin/backup', 'examforge_backup.db')">
                  <i class="bi bi-database-down me-1" aria-hidden="true"></i>Download DB snapshot (.db)
                </button>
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
          <div class="table-responsive" tabindex="0" role="region" aria-label="Storage by user table">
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
                    <span class="badge" :class="u.active ? 'ef-badge-ok' : 'bg-secondary'">
                      {{ u.active ? 'Active' : 'Disabled' }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <!-- TAB 4: SECURITY LOG -->
      <div v-if="activeTab === 'security'" role="tabpanel" aria-labelledby="adminTabSecurity">
        <div class="ef-card">
          <div class="d-flex justify-content-between align-items-center mb-3">
            <h2 class="h5 mb-0">Admin PIN Security Log (Last 50 Events)</h2>
            <button type="button" class="btn btn-outline-secondary btn-sm" @click="loadSecurityLogs">
              <i class="bi bi-arrow-clockwise me-1" aria-hidden="true"></i>Refresh
            </button>
          </div>
          <div class="table-responsive" tabindex="0" role="region" aria-label="Admin security log table">
            <table class="table table-sm align-middle mb-0 small">
              <thead>
                <tr>
                  <th>Time (UTC)</th>
                  <th>Actor</th>
                  <th>Action</th>
                  <th>Target</th>
                  <th>Status</th>
                  <th>IP Hash Prefix</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="entry in securityLogs" :key="entry.id">
                  <td class="ef-mono">{{ (entry.at || '').replace('T', ' ').slice(0, 19) }}</td>
                  <td>{{ entry.username || 'cli' }}</td>
                  <td><span class="badge bg-body-secondary text-body border">{{ entry.action }}</span></td>
                  <td>{{ entry.target_username || '—' }}</td>
                  <td>
                    <span class="badge" :class="entry.ok ? 'ef-badge-ok' : 'bg-danger'">
                      {{ entry.ok ? 'Success' : 'Failed' }}
                    </span>
                  </td>
                  <td class="ef-mono text-muted">{{ entry.ip_hash_prefix || '—' }}</td>
                </tr>
                <tr v-if="securityLogs.length === 0">
                  <td colspan="6" class="text-center text-muted py-3">No Admin security events recorded yet.</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <!-- USER DETAIL SLIDE-OVER DRAWER -->
      <div
        v-if="drawerOpen"
        id="adminUserDrawer"
        class="ef-drawer-backdrop"
        role="dialog"
        aria-modal="true"
        aria-labelledby="adminUserDrawerTitle"
        @click.self="closeUserDrawer"
        @keydown="onDrawerKeydown"
        ref="drawerBackdropRef"
      >
        <div class="ef-drawer-panel shadow-lg" tabindex="-1" ref="drawerPanelRef">
          <div class="d-flex justify-content-between align-items-start gap-2 mb-3">
            <div>
              <h2 id="adminUserDrawerTitle" class="h4 mb-1">
                {{ userDetail?.user?.username || 'Loading user...' }}
              </h2>
              <div v-if="userDetail?.user" class="d-flex flex-wrap gap-1 align-items-center">
                <span class="badge" :class="userDetail.user.is_admin ? 'ef-badge-accent' : 'bg-body-secondary text-body border'">
                  {{ userDetail.user.is_admin ? 'Admin' : 'User' }}
                </span>
                <span v-if="userDetail.user.online" class="badge ef-badge-ok d-inline-flex align-items-center gap-1">
                  <span class="ef-online-dot" aria-hidden="true"></span>
                  <span>Online</span>
                </span>
                <span v-else class="badge" :class="userDetail.user.active ? 'ef-badge-ok' : 'bg-secondary'">
                  {{ userDetail.user.active ? 'Active' : 'Disabled' }}
                </span>
              </div>
            </div>
            <button
              type="button"
              id="adminDrawerCloseBtn"
              class="btn-close"
              aria-label="Close user detail drawer"
              @click="closeUserDrawer"
            ></button>
          </div>

          <div v-if="drawerLoading" class="py-4 text-center text-muted small">Loading user details...</div>

          <template v-else-if="userDetail && userDetail.user">
            <!-- Password Notice & Action Buttons -->
            <div class="alert alert-secondary py-2 px-3 small mb-3">
              Passwords are stored as one-way hashes and cannot be viewed by anyone, including the admin. Use Reset password to give a temporary one.
            </div>

            <div class="d-flex flex-wrap gap-2 mb-3">
              <button
                type="button"
                id="drawerResetPwBtn"
                class="btn btn-outline-secondary btn-sm"
                @click="resetUserPw(userDetail.user.id)"
              >Reset password</button>
              <button
                v-if="userDetail.user.id !== store.user?.id"
                type="button"
                id="drawerToggleActiveBtn"
                class="btn btn-outline-warning btn-sm"
                @click="toggleUser(userDetail.user.id)"
              >{{ userDetail.user.active ? 'Disable' : 'Enable' }}</button>
              <button
                v-if="userDetail.user.id !== store.user?.id"
                type="button"
                id="drawerToggleRoleBtn"
                class="btn btn-outline-primary btn-sm"
                @click="toggleUserRole(userDetail.user)"
              >{{ userDetail.user.is_admin ? 'Remove admin' : 'Make admin' }}</button>
              <button
                v-if="userDetail.user.id !== store.user?.id"
                type="button"
                id="drawerDeleteUserBtn"
                class="btn btn-outline-danger btn-sm"
                @click="promptDeleteUser(userDetail.user)"
              >Delete</button>
            </div>

            <!-- Error Notebook Counts -->
            <div v-if="userDetail.error_counts" class="row g-2 mb-3 small">
              <div class="col-3">
                <div class="ef-summary-card text-center py-2">
                  <div class="text-muted">Unresolved</div>
                  <div class="fw-bold ef-mono">{{ userDetail.error_counts.Unresolved }}</div>
                </div>
              </div>
              <div class="col-3">
                <div class="ef-summary-card text-center py-2">
                  <div class="text-muted">Revised</div>
                  <div class="fw-bold ef-mono">{{ userDetail.error_counts.Revised }}</div>
                </div>
              </div>
              <div class="col-3">
                <div class="ef-summary-card text-center py-2">
                  <div class="text-muted">Mastered</div>
                  <div class="fw-bold ef-mono">{{ userDetail.error_counts.Mastered }}</div>
                </div>
              </div>
              <div class="col-3">
                <div class="ef-summary-card text-center py-2">
                  <div class="text-muted">Total Errors</div>
                  <div class="fw-bold ef-mono">{{ userDetail.error_counts.total }}</div>
                </div>
              </div>
            </div>

            <!-- Drawer Tabs -->
            <div class="btn-group mb-3 flex-wrap" role="tablist" aria-label="User detail sections">
              <button
                id="drawerTabSessions"
                type="button"
                role="tab"
                :aria-selected="drawerTab === 'sessions'"
                class="btn btn-sm"
                :class="drawerTab === 'sessions' ? 'btn-ef-primary' : 'btn-outline-secondary'"
                @click="drawerTab = 'sessions'"
              >Sessions ({{ userDetail.sessions.length }})</button>
              <button
                id="drawerTabLogins"
                type="button"
                role="tab"
                :aria-selected="drawerTab === 'logins'"
                class="btn btn-sm"
                :class="drawerTab === 'logins' ? 'btn-ef-primary' : 'btn-outline-secondary'"
                @click="drawerTab = 'logins'"
              >Logins ({{ userDetail.login_events.length }})</button>
              <button
                id="drawerTabTests"
                type="button"
                role="tab"
                :aria-selected="drawerTab === 'tests'"
                class="btn btn-sm"
                :class="drawerTab === 'tests' ? 'btn-ef-primary' : 'btn-outline-secondary'"
                @click="drawerTab = 'tests'"
              >Tests ({{ userDetail.tests.length }})</button>
              <button
                id="drawerTabAttempts"
                type="button"
                role="tab"
                :aria-selected="drawerTab === 'attempts'"
                class="btn btn-sm"
                :class="drawerTab === 'attempts' ? 'btn-ef-primary' : 'btn-outline-secondary'"
                @click="drawerTab = 'attempts'"
              >Attempts ({{ userDetail.attempts.length }})</button>
            </div>

            <!-- Drawer Tab: Sessions -->
            <div v-if="drawerTab === 'sessions'" role="tabpanel" aria-labelledby="drawerTabSessions">
              <div class="d-flex justify-content-between align-items-center mb-2">
                <span class="small text-muted">Active &amp; recent sessions (retained 30 days after ending)</span>
                <button
                  type="button"
                  id="drawerRevokeAllBtn"
                  class="btn btn-outline-danger btn-sm"
                  :disabled="!userDetail.sessions.some((s) => s.is_active)"
                  @click="revokeAllSessions(userDetail.user.id)"
                >Revoke all</button>
              </div>
              <div class="table-responsive" tabindex="0" role="region" aria-label="User sessions table">
                <table class="table table-sm align-middle small mb-0">
                  <thead>
                    <tr>
                      <th>Device</th>
                      <th>Created</th>
                      <th>Last seen</th>
                      <th>Status</th>
                      <th class="text-end">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="s in userDetail.sessions" :key="s.id">
                      <td>
                        {{ s.device_label }}
                        <span v-if="s.is_current" class="badge ef-badge-info ms-1">Current</span>
                      </td>
                      <td class="ef-mono">{{ formatShortDt(s.created_at) }}</td>
                      <td class="ef-mono">{{ formatShortDt(s.last_seen_at) }}</td>
                      <td>
                        <span v-if="s.is_active" class="badge ef-badge-ok">Active</span>
                        <span v-else class="badge bg-secondary">{{ s.ended_reason || 'Ended' }}</span>
                      </td>
                      <td class="text-end">
                        <button
                          v-if="s.is_active"
                          type="button"
                          class="btn btn-outline-danger btn-sm py-0 px-2"
                          :aria-label="'Revoke session ' + s.id"
                          @click="revokeOneSession(userDetail.user.id, s.id)"
                        >Revoke</button>
                        <span v-else class="text-muted">—</span>
                      </td>
                    </tr>
                    <tr v-if="userDetail.sessions.length === 0">
                      <td colspan="5" class="text-center text-muted py-3">No sessions recorded.</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>

            <!-- Drawer Tab: Logins -->
            <div v-if="drawerTab === 'logins'" role="tabpanel" aria-labelledby="drawerTabLogins">
              <div class="table-responsive" tabindex="0" role="region" aria-label="User login history table">
                <table class="table table-sm align-middle small mb-0">
                  <thead>
                    <tr>
                      <th>Time (UTC)</th>
                      <th>Username tried</th>
                      <th>Result</th>
                      <th>Device</th>
                      <th>IP Hash</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="ev in userDetail.login_events" :key="ev.id">
                      <td class="ef-mono">{{ formatShortDt(ev.at) }}</td>
                      <td>{{ ev.username_tried }}</td>
                      <td>
                        <span class="badge" :class="ev.ok ? 'ef-badge-ok' : 'bg-danger'">
                          {{ ev.ok ? 'Success' : 'Failed' }}
                        </span>
                      </td>
                      <td>{{ ev.device_label }}</td>
                      <td class="ef-mono text-muted">{{ ev.ip_hash_prefix || '—' }}</td>
                    </tr>
                    <tr v-if="userDetail.login_events.length === 0">
                      <td colspan="5" class="text-center text-muted py-3">No login events recorded yet.</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>

            <!-- Drawer Tab: Tests -->
            <div v-if="drawerTab === 'tests'" role="tabpanel" aria-labelledby="drawerTabTests">
              <div class="table-responsive" tabindex="0" role="region" aria-label="User tests table">
                <table class="table table-sm align-middle small mb-0">
                  <thead>
                    <tr>
                      <th>Test Title</th>
                      <th>Type</th>
                      <th>Qs</th>
                      <th>Attempts</th>
                      <th>Best %</th>
                      <th>Last %</th>
                      <th>Last Activity</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="t in userDetail.tests" :key="t.exam_id">
                      <td class="fw-medium">
                        {{ t.title }}
                        <span v-if="t.in_progress" class="badge ef-badge-info ms-1">In progress</span>
                      </td>
                      <td class="ef-mono">{{ t.type }}</td>
                      <td class="ef-mono">{{ t.question_count }}</td>
                      <td class="ef-mono">{{ t.attempts }}</td>
                      <td class="ef-mono">{{ t.best_percent !== null ? t.best_percent + '%' : '—' }}</td>
                      <td class="ef-mono">{{ t.last_percent !== null ? t.last_percent + '%' : '—' }}</td>
                      <td class="ef-mono">{{ formatShortDt(t.last_attempt_at) }}</td>
                    </tr>
                    <tr v-if="userDetail.tests.length === 0">
                      <td colspan="7" class="text-center text-muted py-3">No tests created yet.</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>

            <!-- Drawer Tab: Attempts -->
            <div v-if="drawerTab === 'attempts'" role="tabpanel" aria-labelledby="drawerTabAttempts">
              <div class="table-responsive" tabindex="0" role="region" aria-label="User attempts table">
                <table class="table table-sm align-middle small mb-0">
                  <thead>
                    <tr>
                      <th>Test</th>
                      <th>Started</th>
                      <th>Submitted</th>
                      <th>Score</th>
                      <th>Time</th>
                      <th>Type</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="a in userDetail.attempts" :key="a.id">
                      <td class="fw-medium">{{ a.exam_title }}</td>
                      <td class="ef-mono">{{ formatShortDt(a.started_at) }}</td>
                      <td class="ef-mono">{{ a.submitted_at ? formatShortDt(a.submitted_at) : a.status }}</td>
                      <td class="ef-mono">
                        <template v-if="a.status === 'submitted'">
                          {{ a.score }} / {{ a.max_score }}
                          <span v-if="a.percent !== null">({{ a.percent }}%)</span>
                        </template>
                        <span v-else>—</span>
                      </td>
                      <td class="ef-mono">{{ formatDurationSec(a.time_spent_sec) }}</td>
                      <td>
                        <span class="badge" :class="a.retry ? 'ef-badge-warn' : 'bg-body-secondary text-body border'">
                          {{ a.retry ? 'Retry' : 'Test' }}
                        </span>
                      </td>
                    </tr>
                    <tr v-if="userDetail.attempts.length === 0">
                      <td colspan="6" class="text-center text-muted py-3">No attempts recorded yet.</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </template>
        </div>
      </div>

      <!-- One-Time Reset Password Modal (wiped from memory & DOM on close) -->
      <ef-modal :open="Boolean(resetPasswordModal)" title="Temporary Password" @close="closeResetPasswordModal">
        <div v-if="resetPasswordModal" class="d-flex flex-column gap-3">
          <div class="alert alert-warning py-2 small mb-0" role="status">
            <strong>Shown once. It cannot be shown again.</strong>
            Share this temporary password with <strong>{{ resetPasswordModal.username }}</strong>. All existing sessions were signed out, and they will be asked to choose a new password on next login.
          </div>
          <div>
            <div class="small fw-semibold mb-1">Temporary password</div>
            <div class="d-flex align-items-center gap-2">
              <code id="resetTempPwValue" class="fs-5 px-2 py-1 rounded bg-body-secondary border">{{ resetPasswordModal.temporary_password }}</code>
              <button
                type="button"
                id="resetCopyPwBtn"
                class="btn btn-outline-primary btn-sm"
                @click="copyText(resetPasswordModal.temporary_password, 'Temporary password copied.')"
              >Copy password</button>
            </div>
          </div>
          <div>
            <label for="resetPreparedMsg" class="form-label small fw-semibold mb-1">Prepared message</label>
            <textarea
              id="resetPreparedMsg"
              class="form-control form-control-sm ef-mono"
              rows="3"
              readonly
              :value="preparedResetMessage"
            ></textarea>
            <div class="mt-2 d-flex justify-content-between align-items-center gap-2">
              <button
                type="button"
                id="resetCopyMsgBtn"
                class="btn btn-outline-secondary btn-sm"
                @click="copyText(preparedResetMessage, 'Prepared message copied.')"
              >Copy message</button>
              <button
                type="button"
                id="resetPwCloseBtn"
                class="btn btn-ef-primary btn-sm"
                @click="closeResetPasswordModal"
              >Done</button>
            </div>
          </div>
        </div>
      </ef-modal>

      <!-- Delete User Confirmation Modal (type exact username) -->
      <ef-modal :open="Boolean(deleteTargetUser)" title="Delete User Account" @close="closeDeleteModal">
        <div v-if="deleteTargetUser" class="d-flex flex-column gap-3">
          <p class="mb-0 small">
            Permanently delete <strong>{{ deleteTargetUser.username }}</strong> and all their exams, attempts, sessions, login events, and uploaded files? This cannot be undone.
          </p>
          <div>
            <label for="deleteConfirmUsernameInput" class="form-label small fw-semibold">
              Type <strong>{{ deleteTargetUser.username }}</strong> to confirm
            </label>
            <input
              id="deleteConfirmUsernameInput"
              type="text"
              class="form-control form-control-sm"
              v-model="deleteConfirmInput"
              autocomplete="off"
              :placeholder="deleteTargetUser.username"
            />
          </div>
          <div class="d-flex justify-content-end gap-2">
            <button type="button" class="btn btn-outline-secondary btn-sm" @click="closeDeleteModal">Cancel</button>
            <button
              type="button"
              id="deleteConfirmSubmitBtn"
              class="btn btn-danger btn-sm"
              :disabled="deleteConfirmInput.trim() !== deleteTargetUser.username"
              @click="confirmDeleteUser"
            >Delete Permanently</button>
          </div>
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
    const { ref, reactive, computed, watch, nextTick, onMounted, onUnmounted } = Vue;
    const activeTab = ref("users");
    const users = ref([]);
    const usersSummary = reactive({
      total_users: 0,
      online_now: 0,
      active_this_week: 0,
      disabled: 0,
    });
    const userFilters = reactive({
      search: "",
      status: "",
      sort: "last_seen_desc",
    });
    let filterTimer = null;

    const inviteCode = ref("");
    const resetPasswordModal = ref(null);
    const hosting = ref(null);
    const securityLogs = ref([]);
    const savingHosting = ref(false);
    const deleteTargetUser = ref(null);
    const deleteConfirmInput = ref("");
    const extendModalOpen = ref(false);
    const extendedModalDate = ref("");

    const drawerOpen = ref(false);
    const drawerLoading = ref(false);
    const drawerTab = ref("sessions");
    const userDetail = ref(null);
    const drawerBackdropRef = ref(null);
    const drawerPanelRef = ref(null);
    let previousDrawerFocus = null;

    const unlockedMmSs = computed(() => {
      const s = Math.max(0, Number(store.adminPin.unlockExpiresIn || 0));
      const m = String(Math.floor(s / 60)).padStart(2, "0");
      const r = String(s % 60).padStart(2, "0");
      return `${m}:${r}`;
    });

    const preparedResetMessage = computed(() => {
      if (!resetPasswordModal.value) return "";
      const siteUrl = typeof window !== "undefined" && window.location ? window.location.origin : "";
      const uname = resetPasswordModal.value.username;
      const pwd = resetPasswordModal.value.temporary_password;
      return `Hi ${uname}, your ExamForge login: ${siteUrl} username: ${uname} temporary password: ${pwd} (you will be asked to choose a new password)`;
    });

    function clearAdminState() {
      users.value = [];
      usersSummary.total_users = 0;
      usersSummary.online_now = 0;
      usersSummary.active_this_week = 0;
      usersSummary.disabled = 0;
      inviteCode.value = "";
      resetPasswordModal.value = null;
      hosting.value = null;
      securityLogs.value = [];
      deleteTargetUser.value = null;
      deleteConfirmInput.value = "";
      extendModalOpen.value = false;
      drawerOpen.value = false;
      userDetail.value = null;
    }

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

    function formatUserMb(u) {
      if (typeof u.storage_used_mb === "number") return u.storage_used_mb.toFixed(2);
      return formatMb(u.storage_bytes);
    }

    function formatShortDt(iso) {
      if (!iso) return "Never";
      return String(iso).replace("T", " ").slice(0, 16);
    }

    function formatDurationSec(sec) {
      const total = Math.max(0, Number(sec || 0));
      const m = Math.floor(total / 60);
      const s = total % 60;
      return `${m}m ${s}s`;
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
      if (st === "ok") return "ef-badge-ok";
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
      return "ef-badge-ok";
    }

    function diskIcon(st) {
      if (st === "full") return "bi-exclamation-octagon-fill";
      if (st === "warn") return "bi-exclamation-triangle-fill";
      return "bi-check-circle-fill";
    }

    async function loadUsers() {
      const params = new URLSearchParams();
      if (userFilters.search.trim()) params.set("search", userFilters.search.trim());
      if (userFilters.status) params.set("status", userFilters.status);
      if (userFilters.sort) params.set("sort", userFilters.sort);
      const qs = params.toString();
      const res = await api.get(`/api/admin/users/overview${qs ? "?" + qs : ""}`);
      users.value = res.users || [];
      inviteCode.value = res.invite_code || "";
      if (res.summary) {
        usersSummary.total_users = res.summary.total_users || 0;
        usersSummary.online_now = res.summary.online_now || 0;
        usersSummary.active_this_week = res.summary.active_this_week || 0;
        usersSummary.disabled = res.summary.disabled || 0;
      }
    }

    function onUserFilterInput() {
      clearTimeout(filterTimer);
      filterTimer = setTimeout(() => {
        loadUsers().catch(() => {});
      }, 180);
    }

    function onUserRowClick(evt, uid) {
      if (evt && evt.target && typeof evt.target.closest === "function") {
        if (evt.target.closest("button, a, input, select")) return;
      }
      openUserDrawer(uid);
    }

    function _getDrawerFocusables() {
      if (!drawerPanelRef.value || typeof drawerPanelRef.value.querySelectorAll !== "function") return [];
      return Array.from(
        drawerPanelRef.value.querySelectorAll(
          'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
        )
      );
    }

    function onDrawerKeydown(e) {
      if (e.key === "Escape") {
        e.preventDefault();
        closeUserDrawer();
        return;
      }
      if (e.key === "Tab") {
        const focusables = _getDrawerFocusables();
        if (focusables.length === 0) {
          e.preventDefault();
          return;
        }
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    }

    function _onWindowDrawerEscape(e) {
      if (drawerOpen.value && e.key === "Escape" && !resetPasswordModal.value && !deleteTargetUser.value) {
        e.preventDefault();
        closeUserDrawer();
      }
    }

    async function refreshOpenDrawer(uid) {
      if (!drawerOpen.value) return;
      userDetail.value = await api.get(`/api/admin/users/${uid}/detail`);
    }

    async function openUserDrawer(uid) {
      previousDrawerFocus = typeof document !== "undefined" ? document.activeElement : null;
      drawerTab.value = "sessions";
      drawerOpen.value = true;
      drawerLoading.value = true;
      try {
        userDetail.value = await api.get(`/api/admin/users/${uid}/detail`);
      } catch (err) {
        drawerOpen.value = false;
        if (err && err.code !== "admin_locked") {
          store.toast(err.message, "error");
        }
        return;
      } finally {
        drawerLoading.value = false;
      }
      await nextTick();
      const focusables = _getDrawerFocusables();
      if (focusables.length > 0 && typeof focusables[0].focus === "function") {
        focusables[0].focus();
      } else if (drawerPanelRef.value && typeof drawerPanelRef.value.focus === "function") {
        drawerPanelRef.value.focus();
      }
    }

    function closeUserDrawer() {
      drawerOpen.value = false;
      userDetail.value = null;
      if (previousDrawerFocus && typeof previousDrawerFocus.focus === "function") {
        previousDrawerFocus.focus();
        previousDrawerFocus = null;
      }
    }

    async function revokeOneSession(uid, sid) {
      try {
        await api.post(`/api/admin/users/${uid}/sessions/revoke`, { session_id: sid });
        store.toast("Session revoked.", "success");
        await Promise.all([loadUsers(), refreshOpenDrawer(uid)]);
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function revokeAllSessions(uid) {
      try {
        await api.post(`/api/admin/users/${uid}/sessions/revoke`, { all: true });
        store.toast("All user sessions revoked.", "success");
        await Promise.all([loadUsers(), refreshOpenDrawer(uid)]);
      } catch (err) {
        store.toast(err.message, "error");
      }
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
      try {
        const res = await api.post(`/api/admin/users/${uid}/reset-password`, {});
        resetPasswordModal.value = res;
        await Promise.all([loadUsers(), refreshOpenDrawer(uid)]);
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    function closeResetPasswordModal() {
      resetPasswordModal.value = null;
    }

    async function copyText(txt, okMsg) {
      try {
        if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
          await navigator.clipboard.writeText(txt);
          store.toast(okMsg || "Copied.", "success");
        }
      } catch (_) {
        store.toast("Clipboard copy unavailable — copy manually from the box.", "warning");
      }
    }

    async function toggleUser(uid) {
      try {
        await api.post(`/api/admin/users/${uid}/toggle`, {});
        await Promise.all([loadUsers(), refreshOpenDrawer(uid)]);
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function toggleUserRole(u) {
      try {
        await api.post(`/api/admin/users/${u.id}/role`, { is_admin: !u.is_admin });
        store.toast(u.is_admin ? "Admin role removed." : "User promoted to admin.", "success");
        await Promise.all([loadUsers(), refreshOpenDrawer(u.id)]);
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    function promptDeleteUser(u) {
      deleteConfirmInput.value = "";
      deleteTargetUser.value = u;
    }

    function closeDeleteModal() {
      deleteTargetUser.value = null;
      deleteConfirmInput.value = "";
    }

    async function confirmDeleteUser() {
      if (!deleteTargetUser.value) return;
      if (deleteConfirmInput.value.trim() !== deleteTargetUser.value.username) return;
      const uid = deleteTargetUser.value.id;
      closeDeleteModal();
      try {
        await api.del(`/api/admin/users/${uid}`);
        if (userDetail.value && userDetail.value.user && userDetail.value.user.id === uid) {
          closeUserDrawer();
        }
        await Promise.all([loadUsers(), loadHosting()]);
        store.toast("User deleted.", "info");
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function loadSecurityLogs() {
      const res = await api.get("/api/admin/security-log");
      securityLogs.value = res.logs || [];
    }

    async function loadAllAdminData() {
      if (!store.user || !store.user.is_admin || !store.adminPin.unlocked) return;
      try {
        await Promise.all([loadUsers(), loadHosting(), loadSecurityLogs()]);
      } catch (err) {
        if (err && err.code !== "admin_locked") {
          store.toast(err.message, "error");
        }
      }
    }

    async function unlockAdminPanel() {
      const ok = await store.promptAdminPinUnlock();
      if (ok) await loadAllAdminData();
    }

    async function lockAdminNow() {
      clearAdminState();
      await store.lockAdmin();
    }

    async function downloadAdminAsset(url, filename, refreshAfter = false) {
      try {
        const downloaded = await api.downloadProtected(url, filename);
        if (downloaded && refreshAfter) onBackupClick();
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    watch(
      () => store.adminPin.unlocked,
      (isUnlocked) => {
        if (isUnlocked) {
          loadAllAdminData();
        } else {
          clearAdminState();
        }
      }
    );

    const onAdminLockedEvt = () => clearAdminState();

    onMounted(async () => {
      if (!store.user || !store.user.is_admin) return;
      if (typeof window !== "undefined" && typeof window.addEventListener === "function") {
        window.addEventListener("ef-admin-locked", onAdminLockedEvt);
        window.addEventListener("keydown", _onWindowDrawerEscape);
      }
      await store.refreshAdminPinStatus();
      if (store.adminPin.unlocked) {
        await loadAllAdminData();
      }
    });

    onUnmounted(() => {
      clearTimeout(filterTimer);
      clearAdminState();
      if (typeof window !== "undefined" && typeof window.removeEventListener === "function") {
        window.removeEventListener("ef-admin-locked", onAdminLockedEvt);
        window.removeEventListener("keydown", _onWindowDrawerEscape);
      }
    });

    return {
      store,
      activeTab,
      users,
      usersSummary,
      userFilters,
      usersSortedByStorage,
      inviteCode,
      resetPasswordModal,
      preparedResetMessage,
      hosting,
      securityLogs,
      unlockedMmSs,
      hostingForm,
      savingHosting,
      deleteTargetUser,
      deleteConfirmInput,
      extendModalOpen,
      extendedModalDate,
      drawerOpen,
      drawerLoading,
      drawerTab,
      userDetail,
      drawerBackdropRef,
      drawerPanelRef,
      formatMb,
      formatUserMb,
      formatShortDt,
      formatDurationSec,
      stateBadgeClass,
      stateIcon,
      diskBadgeClass,
      diskIcon,
      loadUsers,
      onUserFilterInput,
      onUserRowClick,
      onDrawerKeydown,
      openUserDrawer,
      closeUserDrawer,
      revokeOneSession,
      revokeAllSessions,
      saveHosting,
      openExtendModal,
      submitExtended,
      onBackupClick,
      regenInvite,
      resetUserPw,
      closeResetPasswordModal,
      copyText,
      toggleUser,
      toggleUserRole,
      promptDeleteUser,
      closeDeleteModal,
      confirmDeleteUser,
      loadSecurityLogs,
      unlockAdminPanel,
      lockAdminNow,
      downloadAdminAsset,
    };
  },
};
if (typeof window !== "undefined") window.AdminView = AdminView;
