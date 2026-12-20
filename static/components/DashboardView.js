/* Section 1: Dashboard & Analysis */

const DashboardView = {
  template: `
    <div>
      <ef-page-header
        title="Your Study Dashboard"
        description="Track your mock-test scores, pacing, and daily study streak."
        help-tip="Switch duration filters (1 Hour / 2 Hour / 3 Hour) to compare test formats, or open My Arena for daily planning."
      >
        <template #actions>
          <ef-segmented
            :options="filterOptions"
            :model-value="filterType"
            aria-label="Filter by exam duration"
            @update:modelValue="setFilter"
          />
        </template>
      </ef-page-header>

      <!-- Admin-Only Hosting & Backups Card (Top of Dashboard) -->
      <section
        v-if="store.user && store.user.is_admin && hosting"
        id="dashboardHostingCard"
        class="ef-card mb-4 ef-hosting-card"
        :class="['ef-hosting-' + hosting.state, hosting.state === 'ok' ? 'py-2 px-3' : '']"
        role="region"
        aria-label="Hosting and Backups"
      >
        <!-- LOCKED COMPACT REMINDER ONLY (never exposes URLs, expiry dates, MBs, or full data while locked) -->
        <div v-if="hosting._reminderOnly || !store.adminPin.unlocked" class="d-flex flex-wrap justify-content-between align-items-center gap-2">
          <div class="d-flex flex-wrap align-items-center gap-2">
            <i
              class="bi"
              :class="hosting.state === 'ok' ? 'bi-check-circle-fill text-success' : hosting.state === 'soon' ? 'bi-exclamation-triangle-fill fs-5' : hosting.state === 'unset' ? 'bi-info-circle-fill fs-5' : 'bi-exclamation-octagon-fill fs-5'"
              aria-hidden="true"
            ></i>
            <span class="small fw-semibold">
              Hosting state: {{ hosting.state }}<template v-if="hosting.days_left !== null && hosting.days_left !== undefined"> · {{ hosting.days_left }} day(s) left</template>
            </span>
            <span class="badge" :class="backupBadgeClass(hosting.backup_state)">Backup: {{ hosting.backup_state }}</span>
            <span v-if="hosting.disk_state && hosting.disk_state !== 'ok'" class="badge bg-warning">Disk: {{ hosting.disk_state }}</span>
          </div>
          <div class="d-flex flex-wrap align-items-center gap-2">
            <button type="button" class="btn btn-sm ef-hosting-btn-primary" @click="unlockAndRun('extend_url')">
              <i class="bi bi-lock-fill me-1" aria-hidden="true"></i>Extend now
            </button>
            <button type="button" class="btn btn-sm ef-hosting-btn" @click="unlockAndRun('extended_modal')">
              <i class="bi bi-calendar-check me-1" aria-hidden="true"></i>I've extended it
            </button>
            <button type="button" class="btn btn-sm ef-hosting-btn" @click="unlockAndRun('ics')">
              <i class="bi bi-calendar-plus me-1" aria-hidden="true"></i>Add to calendar
            </button>
            <button type="button" class="btn btn-sm ef-hosting-btn" @click="unlockAndRun('backup')">
              <i class="bi bi-cloud-download me-1" aria-hidden="true"></i>Download full backup
            </button>
          </div>
        </div>

        <!-- UNSET State (Unlocked) -->
        <div v-else-if="hosting.state === 'unset'" class="d-flex flex-column gap-2">
          <div class="d-flex flex-wrap justify-content-between align-items-center gap-2">
            <div class="d-flex align-items-center gap-2">
              <i class="bi bi-info-circle-fill fs-5" aria-hidden="true"></i>
              <strong>Set your hosting expiry date</strong>
            </div>
            <form @submit.prevent="saveQuickExpiry" class="d-flex flex-wrap align-items-center gap-2">
              <label for="dashQuickExpiry" class="small fw-semibold mb-0">Expiry date</label>
              <input id="dashQuickExpiry" type="date" class="form-control form-control-sm" style="width: auto;" v-model="quickExpiryDate" required />
              <button type="submit" class="btn btn-ef-primary btn-sm">Save</button>
            </form>
          </div>
          <div class="d-flex flex-wrap align-items-center justify-content-between gap-2 pt-1 border-top ef-hosting-subrow">
            <div class="d-flex flex-wrap align-items-center gap-2 small">
              <span class="badge" :class="backupBadgeClass(hosting.backup_state)">
                <i class="bi me-1" :class="backupIcon(hosting.backup_state)" aria-hidden="true"></i>{{ backupText(hosting) }}
              </span>
              <span class="ef-mono" v-if="hosting.disk">Disk: {{ hosting.disk.used_mb }} / {{ hosting.disk.limit_mb }} MB ({{ hosting.disk.pct }}%)</span>
              <span v-if="hosting.disk && hosting.disk.state !== 'ok'" class="badge" :class="hosting.disk.state === 'full' ? 'bg-danger' : 'bg-warning'">
                <i class="bi me-1" :class="hosting.disk.state === 'full' ? 'bi-exclamation-octagon-fill' : 'bi-exclamation-triangle-fill'" aria-hidden="true"></i>{{ hosting.disk.state === 'full' ? 'Disk nearly full' : 'Disk >= 80%' }}
              </span>
            </div>
            <div class="d-flex flex-wrap gap-2">
              <button type="button" @click="downloadProtectedHosting('/api/admin/hosting/calendar.ics', 'examforge-hosting.ics')" class="btn btn-sm ef-hosting-btn">
                <i class="bi bi-calendar-plus me-1" aria-hidden="true"></i>Add to calendar
              </button>
              <button type="button" @click="downloadProtectedHosting('/api/admin/backup/full', 'examforge-full-backup.zip', true)" class="btn btn-sm ef-hosting-btn">
                <i class="bi bi-cloud-download me-1" aria-hidden="true"></i>Download full backup
              </button>
            </div>
          </div>
        </div>

        <!-- OK / SOON / URGENT / OVERDUE States (Unlocked) -->
        <div v-else class="d-flex flex-column gap-2">
          <div class="d-flex flex-wrap justify-content-between align-items-center gap-2">
            <div class="d-flex align-items-center gap-2">
              <i
                class="bi"
                :class="hosting.state === 'ok' ? 'bi-check-circle-fill text-success' : hosting.state === 'soon' ? 'bi-exclamation-triangle-fill fs-5' : 'bi-exclamation-octagon-fill fs-5'"
                aria-hidden="true"
              ></i>
              <span v-if="hosting.state === 'ok'" class="small fw-medium">
                Hosting extend due in {{ hosting.days_left }} days ({{ hosting.expiry_date }})
              </span>
              <strong v-else-if="hosting.state === 'soon'">
                Extend your PythonAnywhere app within {{ hosting.days_left }} days ({{ hosting.expiry_date }})
              </strong>
              <strong v-else-if="hosting.state === 'urgent'">
                Extend today ({{ hosting.expiry_date }})
              </strong>
              <strong v-else>
                Your app may already be offline, extend now (expired {{ hosting.expiry_date }})
              </strong>
            </div>

            <div class="d-flex flex-wrap align-items-center gap-2">
              <a
                :href="hosting.extend_url || 'https://www.pythonanywhere.com/'"
                target="_blank"
                rel="noopener noreferrer"
                class="btn btn-sm ef-hosting-btn-primary"
              >
                <i class="bi bi-box-arrow-up-right me-1" aria-hidden="true"></i>Extend now
              </a>
              <button type="button" class="btn btn-sm ef-hosting-btn" @click="openExtendModal">
                <i class="bi bi-calendar-check me-1" aria-hidden="true"></i>I've extended it
              </button>
              <button type="button" @click="downloadProtectedHosting('/api/admin/hosting/calendar.ics', 'examforge-hosting.ics')" class="btn btn-sm ef-hosting-btn">
                <i class="bi bi-calendar-plus me-1" aria-hidden="true"></i>Add to calendar
              </button>
              <button type="button" @click="downloadProtectedHosting('/api/admin/backup/full', 'examforge-full-backup.zip', true)" class="btn btn-sm ef-hosting-btn">
                <i class="bi bi-cloud-download me-1" aria-hidden="true"></i>Download full backup
              </button>
            </div>
          </div>

          <div class="d-flex flex-wrap align-items-center justify-content-between gap-3 pt-1 border-top ef-hosting-subrow">
            <div class="d-flex flex-wrap align-items-center gap-2 small">
              <span class="badge" :class="backupBadgeClass(hosting.backup_state)">
                <i class="bi me-1" :class="backupIcon(hosting.backup_state)" aria-hidden="true"></i>{{ backupText(hosting) }}
              </span>
              <span v-if="hosting.disk && hosting.disk.state !== 'ok'" class="badge" :class="hosting.disk.state === 'full' ? 'bg-danger' : 'bg-warning'">
                <i class="bi me-1" :class="hosting.disk.state === 'full' ? 'bi-exclamation-octagon-fill' : 'bi-exclamation-triangle-fill'" aria-hidden="true"></i>{{ hosting.disk.state === 'full' ? 'Disk >= 95%' : 'Disk >= 80%' }}
              </span>
            </div>
            <div v-if="hosting.disk" class="d-flex align-items-center gap-2 flex-grow-1" style="max-width: 320px;">
              <span class="small ef-mono text-nowrap">Disk: {{ hosting.disk.used_mb }}/{{ hosting.disk.limit_mb }} MB</span>
              <div
                class="progress flex-grow-1"
                style="height: 8px; min-width: 80px;"
                role="progressbar"
                aria-label="Server disk usage"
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
            </div>
          </div>
        </div>
      </section>

      <!-- Resume In-Progress Test Banner -->
      <div v-if="summary && summary.resume_attempt" class="ef-card mb-4 border-warning d-flex flex-wrap justify-content-between align-items-center gap-3">
        <div>
          <span class="badge bg-warning text-dark me-2">In Progress</span>
          <strong>{{ summary.resume_attempt.exam_title }}</strong>
          <span class="text-muted small ms-2">({{ formatTime(summary.resume_attempt.remaining_sec) }} remaining)</span>
        </div>
        <button class="btn btn-ef-primary btn-sm" @click="$router.push('/exam/' + summary.resume_attempt.id)">
          <i class="bi bi-play-fill me-1"></i>Resume Test
        </button>
      </div>

      <!-- My Arena Quick Workspace Card -->
      <section id="dashboardArenaCard" class="ef-card mb-4 border-primary-subtle" aria-label="My Arena workspace">
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-3">
          <div>
            <div class="d-flex flex-wrap align-items-center gap-2 mb-1">
              <i class="bi bi-bullseye text-primary" aria-hidden="true"></i>
              <h2 class="h6 fw-bold mb-0">My Arena</h2>
              <span class="badge bg-secondary-subtle text-body">Private</span>
              <span v-if="store.arenaSummary && store.arenaSummary.active_timer" class="badge bg-danger">LIVE Timer</span>
            </div>
            <div class="small text-body-secondary d-flex flex-wrap gap-3">
              <span>Today: <strong class="text-body">{{ store.arenaSummary ? store.arenaSummary.today_done : 0 }}/{{ store.arenaSummary ? store.arenaSummary.today_total : 0 }}</strong> tasks</span>
              <span>Arena Streak: <strong class="text-body">{{ store.arenaSummary ? store.arenaSummary.streak : 0 }}d</strong></span>
            </div>
          </div>
          <div class="d-flex flex-wrap gap-2">
            <router-link to="/arena" class="btn btn-ef-primary btn-sm">
              <i class="bi bi-arrow-right-circle me-1" aria-hidden="true"></i>Open My Arena
            </router-link>
          </div>
        </div>
      </section>

      <!-- First-Run 4-Step Checklist Card (auto-ticked from real state) -->
      <section v-if="showChecklist" id="dashboardChecklistCard" class="ef-card mb-4" aria-label="Getting started checklist">
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2">
          <div>
            <h2 class="ef-h3 mb-0">Start in 4 calm steps ({{ checklistDoneCount }}/4 done)</h2>
            <p class="ef-text-secondary mb-0">Your first loop from paper upload to mastery tracking.</p>
          </div>
          <button type="button" class="btn btn-outline-secondary btn-sm ef-touch-target" @click="hideChecklist">Hide guide</button>
        </div>
        <div class="row g-2">
          <div v-for="step in checklistSteps" :key="step.id" class="col-12 col-sm-6 col-xl-3">
            <router-link
              :to="step.to"
              class="d-flex align-items-center gap-2 p-2 rounded-3 border text-decoration-none h-100"
              :style="step.done ? 'background: var(--ef-success-soft); border-color: var(--ef-success); color: var(--ef-text);' : 'background: var(--ef-bg-raised); color: var(--ef-text);'"
            >
              <i class="bi fs-5" :class="step.done ? 'bi-check-circle-fill text-success' : 'bi-circle text-muted'" aria-hidden="true"></i>
              <span class="small fw-semibold">{{ step.label }}</span>
            </router-link>
          </div>
        </div>
      </section>

      <!-- Loading Skeleton -->
      <div v-if="loading" class="row g-3 mb-4">
        <div class="col-6 col-md-4 col-xl-2" v-for="i in 5" :key="i">
          <div class="ef-card"><div class="ef-skeleton" style="height: 64px;"></div></div>
        </div>
      </div>

      <template v-else-if="summary">
        <!-- Hero Stats -->
        <div class="row g-3 mb-4">
          <div class="col-6 col-md-4 col-xl">
            <div class="ef-card h-100">
              <div class="ef-text-secondary mb-1"><i class="bi bi-journal-check me-1" aria-hidden="true"></i>Tests Taken</div>
              <div class="fs-3 fw-bold ef-heading ef-tabular">{{ summary.hero.tests_taken }}</div>
            </div>
          </div>
          <div class="col-6 col-md-4 col-xl">
            <div class="ef-card h-100">
              <div class="ef-text-secondary mb-1"><i class="bi bi-graph-up-arrow me-1" aria-hidden="true"></i>Avg Score</div>
              <div class="fs-3 fw-bold ef-heading ef-tabular">{{ summary.hero.avg_score_pct }}%</div>
            </div>
          </div>
          <div class="col-6 col-md-4 col-xl">
            <div class="ef-card h-100">
              <div class="ef-text-secondary mb-1"><i class="bi bi-bullseye me-1" aria-hidden="true"></i>Accuracy</div>
              <div class="fs-3 fw-bold ef-heading ef-tabular">{{ summary.hero.accuracy_pct }}%</div>
            </div>
          </div>
          <div class="col-6 col-md-6 col-xl">
            <div class="ef-card h-100">
              <div class="ef-text-secondary mb-1"><i class="bi bi-clock-history me-1" aria-hidden="true"></i>Study Time</div>
              <div class="fs-3 fw-bold ef-heading ef-tabular">{{ formatDuration(summary.hero.total_study_time_sec) }}</div>
            </div>
          </div>
          <div class="col-12 col-md-6 col-xl">
            <div class="ef-card h-100">
              <div class="d-flex justify-content-between align-items-center mb-1">
                <span class="ef-text-secondary"><i class="bi bi-fire text-warning me-1" aria-hidden="true"></i>Streak &amp; Goal</span>
                <span class="badge ef-badge-accent ef-tabular">{{ summary.hero.streak_days }}d streak</span>
              </div>
              <div class="small fw-semibold ef-tabular mb-1">{{ summary.hero.today_questions }} / {{ summary.hero.daily_goal_questions }} Qs today</div>
              <div class="progress" style="height: 6px;">
                <div class="progress-bar" :style="{ width: goalPct + '%', background: 'var(--ef-accent)' }"></div>
              </div>
            </div>
          </div>
        </div>

        <!-- Insight Cards -->
        <div class="row g-3 mb-4">
          <div class="col-md-6" v-for="(ins, idx) in summary.insights" :key="idx">
            <div class="ef-card h-100 d-flex align-items-start gap-3">
              <span class="badge rounded-pill p-2" :class="'bg-' + ins.type">
                <i class="bi" :class="ins.type === 'warning' ? 'bi-exclamation-triangle' : ins.type === 'success' ? 'bi-trophy' : 'bi-lightbulb'"></i>
              </span>
              <div>
                <div class="fw-semibold mb-1">{{ ins.title }}</div>
                <div class="small text-muted">{{ ins.text }}</div>
              </div>
            </div>
          </div>
        </div>

        <!-- Charts Row -->
        <div class="row g-3 mb-4" v-if="summary.hero.tests_taken > 0">
          <div class="col-lg-6">
            <div class="ef-card h-100">
              <h2 class="ef-h3 mb-3">Your score over time</h2>
              <div style="height: 240px;"><canvas ref="trendCanvas"></canvas></div>
            </div>
          </div>
          <div class="col-lg-6">
            <div class="ef-card h-100">
              <h2 class="ef-h3 mb-3">Accuracy by subject</h2>
              <div style="height: 240px;"><canvas ref="subjectCanvas"></canvas></div>
            </div>
          </div>
          <div class="col-lg-6">
            <div class="ef-card h-100">
              <h2 class="ef-h3 mb-3">Pacing per question</h2>
              <div style="height: 220px;"><canvas ref="timeCanvas"></canvas></div>
            </div>
          </div>
          <div class="col-lg-6">
            <div class="ef-card h-100">
              <h2 class="ef-h3 mb-3">How you answered</h2>
              <div style="height: 220px;"><canvas ref="donutCanvas"></canvas></div>
            </div>
          </div>
          <div class="col-12" v-if="summary.charts.difficulty_accuracy && summary.charts.difficulty_accuracy.length">
            <div class="ef-card">
              <h2 class="h6 mb-3">Accuracy by Difficulty</h2>
              <div class="row g-3">
                <div class="col-md-4" v-for="d in summary.charts.difficulty_accuracy" :key="d.difficulty">
                  <div class="d-flex justify-content-between small mb-1">
                    <span class="fw-semibold">{{ d.difficulty }}</span>
                    <span>{{ d.accuracy_pct }}% ({{ d.correct }}/{{ d.attempted }})</span>
                  </div>
                  <div class="progress" style="height: 8px;">
                    <div
                      class="progress-bar"
                      :class="d.difficulty === 'Easy' ? 'bg-success' : d.difficulty === 'Medium' ? 'bg-warning' : 'bg-danger'"
                      :style="{ width: d.accuracy_pct + '%' }"
                    ></div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Empty State if no tests taken -->
        <div v-else class="ef-card mb-4">
          <ef-empty-state
            kind="exams"
            title="No completed tests yet"
            description="Take your first mock test to unlock score trends, subject accuracy, and pacing insights."
            primary-label="Go to Take Test"
            @primary="$router.push('/take-test')"
          />
        </div>

        <!-- Study Activity Heatmap + Recent Attempts -->
        <div class="row g-3">
          <div class="col-lg-5">
            <div class="ef-card h-100">
              <h2 class="h6 mb-2">90-Day Study Activity</h2>
              <p class="text-muted small mb-3">Each square represents one day of practice.</p>
              <div class="ef-heatmap">
                <div
                  v-for="cell in summary.heatmap"
                  :key="cell.date"
                  class="ef-heat-cell"
                  :class="cell.count >= 20 ? 'lvl-3' : cell.count >= 10 ? 'lvl-2' : cell.count > 0 ? 'lvl-1' : ''"
                  :title="cell.date + ': ' + cell.count + ' questions'"
                ></div>
              </div>
            </div>
          </div>
          <div class="col-lg-7">
            <div class="ef-card h-100">
              <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
                <h2 class="h6 mb-0">Recent Attempts</h2>
                <div class="d-flex flex-wrap align-items-center gap-2" v-if="(summary.recent_attempts || []).length > 0">
                  <label for="dashRecentSearch" class="visually-hidden">Search taken tests</label>
                  <input
                    id="dashRecentSearch"
                    type="search"
                    aria-label="Search taken tests"
                    class="form-control form-control-sm ef-touch-target"
                    style="width: 170px;"
                    placeholder="Search tests..."
                    v-model="recentSearch"
                  />
                  <select id="dashRecentSort" aria-label="Sort recent tests by date" class="form-select form-select-sm ef-touch-target" style="width: auto;" v-model="recentSort">
                    <option value="newest">Newest first</option>
                    <option value="oldest">Oldest first</option>
                  </select>
                </div>
              </div>
              <div v-if="summary.recent_attempts.length === 0" class="text-muted small">No attempts recorded yet.</div>
              <div v-else-if="filteredRecentAttempts.length === 0" class="text-muted small">No taken tests match "{{ recentSearch }}".</div>
              <div v-else class="table-responsive">
                <table class="table table-sm align-middle mb-0">
                  <thead>
                    <tr>
                      <th scope="col">Test</th>
                      <th scope="col">Date</th>
                      <th scope="col">Type</th>
                      <th scope="col">Score</th>
                      <th scope="col">Correct / Wrong</th>
                      <th scope="col"><span class="visually-hidden">Actions</span></th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="att in filteredRecentAttempts" :key="att.id">
                      <td class="fw-medium">{{ att.exam_title }}</td>
                      <td class="small text-muted">{{ formatRecentDate(att.submitted_at || att.started_at) || '—' }}</td>
                      <td><span class="badge ef-badge-accent">{{ att.exam_type }}</span></td>
                      <td class="ef-mono">{{ att.score }} / {{ att.max_score }}</td>
                      <td class="small">
                        <span class="text-success">{{ att.correct_count }}✓</span> ·
                        <span class="text-danger">{{ att.wrong_count }}✗</span>
                      </td>
                      <td class="text-end">
                        <div class="d-inline-flex gap-1 align-items-center">
                          <button class="btn btn-sm btn-outline-primary" @click="openDeepAnalysis(att.id)">
                            Deep Analysis
                          </button>
                          <button
                            v-if="att.exam_id"
                            type="button"
                            class="btn btn-sm btn-outline-danger dash-remove-exam-btn"
                            :aria-label="'Remove test ' + att.exam_title"
                            title="Remove test everywhere"
                            @click="deleteDashboardExam(att.exam_id, att.exam_title)"
                          >
                            <i class="bi bi-trash3" aria-hidden="true"></i>
                          </button>
                        </div>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>

        <!-- Hierarchical Topic Mastery Tree & STEM Breakdown -->
        <div class="ef-card mt-4" v-if="summary.taxonomy && (summary.taxonomy.topic_tree.length || summary.taxonomy.tag_accuracy.length)">
          <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
            <div>
              <h2 class="h6 mb-0">Topic Mastery &amp; Taxonomy</h2>
              <small class="text-muted">Hierarchical accuracy and pacing across topic paths, tags, and years.</small>
            </div>
            <button type="button" class="btn btn-outline-secondary btn-sm" @click="weakestFirst = !weakestFirst">
              {{ weakestFirst ? 'Tree View' : 'Weakest First' }}
            </button>
          </div>
          <div v-if="!weakestFirst && summary.taxonomy.topic_tree.length" class="table-responsive mb-3" tabindex="0">
            <table class="table table-sm align-middle mb-0 small">
              <thead>
                <tr>
                  <th scope="col">Topic Path</th>
                  <th scope="col">Attempted</th>
                  <th scope="col">Accuracy</th>
                  <th scope="col">Avg Time</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="node in visibleTopicNodes" :key="node.path">
                  <th scope="row" class="fw-normal">
                    <span :style="{ paddingLeft: (node.level * 18) + 'px' }" class="d-inline-flex align-items-center gap-1">
                      <button
                        v-if="node.hasChildren"
                        type="button"
                        class="btn btn-link btn-sm p-0 text-decoration-none text-body"
                        :aria-label="(expandedTopics[node.path] ? 'Collapse ' : 'Expand ') + node.name"
                        @click="toggleTopicBranch(node.path)"
                      >
                        <i class="bi" :class="expandedTopics[node.path] ? 'bi-chevron-down' : 'bi-chevron-right'" aria-hidden="true"></i>
                      </button>
                      <span v-else class="text-muted">·</span>
                      <span :class="node.level === 0 ? 'fw-semibold' : ''">{{ node.name }}</span>
                    </span>
                  </th>
                  <td class="ef-mono">{{ node.correct }}/{{ node.attempted }}</td>
                  <td>
                    <span class="badge" :class="node.accuracy_pct >= 70 ? 'text-bg-success' : (node.accuracy_pct >= 40 ? 'text-bg-warning' : 'text-bg-danger')">
                      {{ node.accuracy_pct }}%
                    </span>
                  </td>
                  <td class="ef-mono">{{ node.avg_time_sec }}s</td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-else-if="summary.taxonomy.weakest_topics.length" class="table-responsive mb-3" tabindex="0">
            <table class="table table-sm align-middle mb-0 small">
              <thead>
                <tr>
                  <th scope="col">Weakest Topics</th>
                  <th scope="col">Attempted</th>
                  <th scope="col">Accuracy</th>
                  <th scope="col">Avg Time</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="wt in summary.taxonomy.weakest_topics" :key="wt.path">
                  <th scope="row" class="fw-medium">{{ wt.path }}</th>
                  <td class="ef-mono">{{ wt.correct }}/{{ wt.attempted }}</td>
                  <td><span class="badge text-bg-danger">{{ wt.accuracy_pct }}%</span></td>
                  <td class="ef-mono">{{ wt.avg_time_sec }}s</td>
                </tr>
              </tbody>
            </table>
          </div>
          <div class="d-flex flex-wrap gap-2" v-if="summary.taxonomy.tag_accuracy.length || summary.taxonomy.year_accuracy.length">
            <span v-for="tg in summary.taxonomy.tag_accuracy.slice(0, 8)" :key="'tg-' + tg.tag" class="badge bg-body-secondary text-body border">
              #{{ tg.tag }} · {{ tg.accuracy_pct }}%
            </span>
            <span v-for="yr in summary.taxonomy.year_accuracy" :key="'yr-' + yr.year" class="badge bg-body-secondary text-body border">
              {{ yr.year }} · {{ yr.accuracy_pct }}%
            </span>
          </div>
        </div>
      </template>

      <!-- Per-Test Deep Analysis Modal -->
      <div class="ef-modal-backdrop" v-if="deepAnalysis" @click.self="deepAnalysis = null">
        <div class="ef-modal-card shadow-lg" style="max-width: 780px;">
          <div class="d-flex justify-content-between align-items-center mb-3">
            <div>
              <h2 class="h5 mb-0">{{ deepAnalysis.attempt.exam_title }} — Deep Analysis</h2>
              <small class="text-muted">Ideal pace: {{ deepAnalysis.ideal_sec_per_q }}s / question</small>
            </div>
            <button class="btn-close" @click="deepAnalysis = null"></button>
          </div>
          <div class="row g-2 mb-3">
            <div class="col-4">
              <div class="ef-mini-goal-card text-center">
                <div class="small text-muted">vs History</div>
                <div class="fw-bold" :class="deepAnalysis.delta_vs_history >= 0 ? 'text-success' : 'text-danger'">
                  {{ deepAnalysis.delta_vs_history >= 0 ? '+' : '' }}{{ deepAnalysis.delta_vs_history }}%
                </div>
              </div>
            </div>
            <div class="col-4">
              <div class="ef-mini-goal-card text-center">
                <div class="small text-muted">Silly Mistakes</div>
                <div class="fw-bold text-warning">{{ deepAnalysis.silly_mistakes }}</div>
              </div>
            </div>
            <div class="col-4">
              <div class="ef-mini-goal-card text-center">
                <div class="small text-muted">Concept Gaps</div>
                <div class="fw-bold text-danger">{{ deepAnalysis.concept_gaps }}</div>
              </div>
            </div>
          </div>
          <div class="table-responsive" style="max-height: 360px;">
            <table class="table table-sm align-middle">
              <thead>
                <tr><th>Q#</th><th>Subject / Topic</th><th>Time</th><th>Difficulty</th><th>Result</th></tr>
              </thead>
              <tbody>
                <tr v-for="q in deepAnalysis.questions" :key="q.question_id">
                  <td>Q{{ q.number }}</td>
                  <td class="small">{{ q.subject }} · <span class="text-muted">{{ q.topic }}</span></td>
                  <td class="ef-mono small">{{ q.time_spent_sec }}s</td>
                  <td><span class="badge bg-secondary">{{ q.difficulty }}</span></td>
                  <td>
                    <span v-if="q.is_correct === true" class="badge bg-success">Correct</span>
                    <span v-else-if="q.is_correct === false" class="badge bg-danger">{{ q.mistake_type || 'Wrong' }}</span>
                    <span v-else class="badge bg-secondary">Skipped</span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
      <!-- Confirm Hosting Extended Modal -->
      <ef-modal :open="extendModalOpen" title="Confirm Hosting Extended" @close="extendModalOpen = false">
        <p class="small text-muted mb-3">Use the exact date shown on the PythonAnywhere Web tab</p>
        <form @submit.prevent="submitExtended" class="d-flex flex-column gap-3">
          <div>
            <label for="dashExtendedExpiry" class="form-label small fw-semibold">New Expiry Date</label>
            <input id="dashExtendedExpiry" type="date" class="form-control" v-model="extendedModalDate" required />
          </div>
          <div class="d-flex justify-content-end gap-2">
            <button type="button" class="btn btn-outline-secondary btn-sm" @click="extendModalOpen = false">Cancel</button>
            <button type="submit" class="btn btn-ef-primary btn-sm">Save New Expiry</button>
          </div>
        </form>
      </ef-modal>
    </div>
  `,

  setup() {
    const { ref, reactive, computed, onMounted, onUnmounted, nextTick } = Vue;
    const filterType = ref("all");
    const filterOptions = [
      { id: "all", label: "All" },
      { id: "1h", label: "1 Hour" },
      { id: "2h", label: "2 Hour" },
      { id: "3h", label: "3 Hour" },
    ];
    const checklistHidden = ref((() => {
      try { return localStorage.getItem("ef_dash_checklist_hidden") === "1"; } catch (_) { return false; }
    })());
    const loading = ref(true);
    const summary = ref(null);
    const deepAnalysis = ref(null);
    const hosting = ref(null);
    const quickExpiryDate = ref("");
    const extendModalOpen = ref(false);
    const extendedModalDate = ref("");
    const weakestFirst = ref(false);
    const expandedTopics = reactive({});
    const recentSearch = ref("");
    const recentSort = ref("newest");

    function formatRecentDate(isoStr) {
      if (!isoStr) return "";
      const dt = new Date(isoStr);
      if (Number.isNaN(dt.getTime())) return "";
      try {
        return new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric", year: "numeric" }).format(dt);
      } catch (_) {
        return isoStr.slice(0, 10);
      }
    }

    const filteredRecentAttempts = computed(() => {
      const list = Array.isArray(summary.value?.recent_attempts) ? [...summary.value.recent_attempts] : [];
      const q = recentSearch.value.trim().toLowerCase();
      const matched = q
        ? list.filter((att) => `${att.exam_title || ""} ${att.exam_type || ""} ${formatRecentDate(att.submitted_at || att.started_at)}`.toLowerCase().includes(q))
        : list;
      const dir = recentSort.value === "oldest" ? 1 : -1;
      matched.sort((a, b) => {
        const ta = Date.parse(a.submitted_at || a.started_at || "") || 0;
        const tb = Date.parse(b.submitted_at || b.started_at || "") || 0;
        if (ta !== tb) return (ta - tb) * dir;
        return ((Number(a.id) || 0) - (Number(b.id) || 0)) * dir;
      });
      return q ? matched : matched.slice(0, 8);
    });

    async function deleteDashboardExam(examId, examTitle) {
      if (!examId) return;
      try {
        await api.del(`/api/exams/${examId}`);
        if (store.user?.id && typeof localDb !== "undefined" && localDb.clearSwrCache) {
          await localDb.clearSwrCache(store.user.id);
        }
        store.toast(`Removed "${examTitle || "test"}" from your library, solutions & errors.`, "info", async () => {
          await api.post(`/api/exams/${examId}/restore`, {});
          if (store.user?.id && typeof localDb !== "undefined" && localDb.clearSwrCache) {
            await localDb.clearSwrCache(store.user.id);
          }
          await load();
        });
        await load();
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    const checklistSteps = computed(() => {
      const hero = summary.value?.hero || {};
      const testsTaken = Number(hero.tests_taken || 0);
      const recentLen = (summary.value?.recent_attempts || []).length;
      const arenaTot = Number(store.arenaSummary?.today_total || 0) + Number(store.arenaSummary?.today_done || 0);
      return [
        { id: "upload", label: "1. Upload a paper", to: "/take-test", done: testsTaken > 0 || recentLen > 0 || Boolean(summary.value?.resume_attempt) },
        { id: "test", label: "2. Take a test", to: "/take-test", done: testsTaken > 0 },
        { id: "errors", label: "3. Review mistakes", to: "/errors", done: testsTaken > 0 },
        { id: "arena", label: "4. Plan in My Arena", to: "/arena", done: arenaTot > 0 || Number(store.arenaSummary?.streak || 0) > 0 },
      ];
    });
    const checklistDoneCount = computed(() => checklistSteps.value.filter((s) => s.done).length);
    const showChecklist = computed(() => Boolean(summary.value && !checklistHidden.value && checklistDoneCount.value < 4));
    function hideChecklist() {
      checklistHidden.value = true;
      try { localStorage.setItem("ef_dash_checklist_hidden", "1"); } catch (_) {}
    }

    function toggleTopicBranch(path) {
      expandedTopics[path] = !expandedTopics[path];
    }

    const visibleTopicNodes = computed(() => {
      const tree = summary.value?.taxonomy?.topic_tree || [];
      const out = [];
      function walk(nodes) {
        for (const n of nodes) {
          const hasChildren = Array.isArray(n.children) && n.children.length > 0;
          out.push({ ...n, hasChildren });
          if (hasChildren && expandedTopics[n.path]) {
            walk(n.children);
          }
        }
      }
      walk(tree);
      return out;
    });

    function addDaysIso(days) {
      const d = new Date();
      d.setDate(d.getDate() + Number(days || 30));
      const y = d.getFullYear();
      const m = String(d.getMonth() + 1).padStart(2, "0");
      const day = String(d.getDate()).padStart(2, "0");
      return `${y}-${m}-${day}`;
    }

    function backupBadgeClass(st) {
      if (st === "due") return "ef-badge-warn";
      if (st === "never") return "ef-badge-info";
      return "ef-badge-ok";
    }

    function backupIcon(st) {
      if (st === "due") return "bi-exclamation-triangle-fill";
      if (st === "never") return "bi-info-circle-fill";
      return "bi-check-circle-fill";
    }

    function backupText(h) {
      if (!h || h.backup_state === "never") return "Last backup: Never";
      if (h.backup_state === "due") return `Last backup: ${h.backup_age_days}d ago (due)`;
      return h.backup_age_days === 0 ? "Last backup: Today" : `Last backup: ${h.backup_age_days}d ago`;
    }

    async function loadHostingCard(forceRefresh = false) {
      if (!store.user || !store.user.is_admin) return;
      try {
        if (!forceRefresh && store.adminPin.checked && !store.adminPin.unlocked && store.hostingReminder) {
          const cardObj = Object.assign({ _reminderOnly: true }, store.hostingReminder);
          hosting.value = cardObj;
          store.hostingStatus = cardObj;
          return;
        }
        await store.refreshAdminPinStatus();
        if (store.adminPin.unlocked) {
          const res = await api.get("/api/admin/hosting");
          hosting.value = res;
          store.hostingStatus = res;
          if (!quickExpiryDate.value) {
            quickExpiryDate.value = addDaysIso(res.extend_days || 30);
          }
        } else {
          const rem = await api.get("/api/admin/hosting/reminder");
          const cardObj = Object.assign({ _reminderOnly: true }, rem);
          hosting.value = cardObj;
          store.hostingReminder = rem;
          store.hostingStatus = cardObj;
        }
      } catch (_) {}
    }

    async function unlockAndRun(actionName) {
      const ok = await store.promptAdminPinUnlock();
      if (!ok) return;
      await loadHostingCard(true);
      if (actionName === "extend_url") {
        window.open(hosting.value?.extend_url || "https://www.pythonanywhere.com/", "_blank", "noopener,noreferrer");
      } else if (actionName === "extended_modal") {
        openExtendModal();
      } else if (actionName === "ics") {
        await downloadProtectedHosting("/api/admin/hosting/calendar.ics", "examforge-hosting.ics");
      } else if (actionName === "backup") {
        await downloadProtectedHosting("/api/admin/backup/full", "examforge-full-backup.zip", true);
      }
    }

    async function downloadProtectedHosting(url, filename, refreshAfter = false) {
      try {
        const downloaded = await api.downloadProtected(url, filename);
        if (downloaded && refreshAfter) onBackupClick();
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function saveQuickExpiry() {
      try {
        const res = await api.put("/api/admin/hosting", {
          provider: hosting.value?.provider && hosting.value.provider !== "none" ? hosting.value.provider : "pythonanywhere",
          expiry_date: quickExpiryDate.value,
        });
        hosting.value = res;
        store.hostingStatus = res;
        store.toast("Hosting expiry date saved!", "success");
      } catch (err) {
        store.toast(err.message, "error");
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
        extendModalOpen.value = false;
        store.toast("Hosting expiry updated!", "success");
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    function onBackupClick() {
      setTimeout(() => loadHostingCard(), 1500);
      setTimeout(() => loadHostingCard(), 4000);
    }

    const trendCanvas = ref(null);
    const subjectCanvas = ref(null);
    const timeCanvas = ref(null);
    const donutCanvas = ref(null);
    let chartInstances = [];

    const goalPct = computed(() => {
      if (!summary.value) return 0;
      const g = summary.value.hero.daily_goal_questions || 30;
      return Math.min(100, Math.round((summary.value.hero.today_questions / g) * 100));
    });

    function destroyCharts() {
      chartInstances.forEach((c) => c.destroy());
      chartInstances = [];
    }

    function getCssThemeTokens() {
      const cs = typeof getComputedStyle === "function" ? getComputedStyle(document.documentElement) : null;
      const getVar = (name, fallback) => (cs ? cs.getPropertyValue(name).trim() || fallback : fallback);
      return {
        text: getVar("--ef-text", "#1e293b"),
        muted: getVar("--ef-text-muted", "#64748b"),
        border: getVar("--ef-border", "#e2e8f0"),
        accent: getVar("--ef-accent", "#4f46e5"),
        accentSoft: getVar("--ef-accent-soft", "rgba(79, 70, 229, 0.15)"),
      };
    }

    async function renderCharts() {
      destroyCharts();
      if (!summary.value || summary.value.hero.tests_taken === 0) return;
      if (typeof Chart === "undefined" && window.EfVendor?.ensureChartJs) {
        await window.EfVendor.ensureChartJs();
      }
      if (typeof Chart === "undefined") return;

      const tk = getCssThemeTokens();
      const baseScales = {
        x: { ticks: { color: tk.muted }, grid: { color: tk.border } },
        y: { min: 0, max: 100, ticks: { color: tk.muted }, grid: { color: tk.border } },
      };
      const basePlugins = { legend: { labels: { color: tk.text } } };

      const charts = summary.value.charts;
      if (trendCanvas.value) {
        chartInstances.push(
          new Chart(trendCanvas.value, {
            type: "line",
            data: {
              labels: charts.score_trend.map((d) => d.label),
              datasets: [{
                label: "Score %",
                data: charts.score_trend.map((d) => d.score_pct),
                borderColor: tk.accent,
                backgroundColor: tk.accentSoft,
                fill: true,
                tension: 0.3,
              }],
            },
            options: { responsive: true, maintainAspectRatio: false, scales: baseScales, plugins: basePlugins },
          })
        );
      }
      if (subjectCanvas.value) {
        chartInstances.push(
          new Chart(subjectCanvas.value, {
            type: "bar",
            data: {
              labels: charts.subject_accuracy.map((s) => s.subject),
              datasets: [{
                label: "Accuracy %",
                data: charts.subject_accuracy.map((s) => s.accuracy_pct),
                backgroundColor: [tk.accent, "#10b981", "#f59e0b", "#8b5cf6", "#06b6d4"],
                borderRadius: 6,
              }],
            },
            options: { responsive: true, maintainAspectRatio: false, scales: baseScales, plugins: basePlugins },
          })
        );
      }
      if (timeCanvas.value) {
        const tc = charts.time_comparison;
        chartInstances.push(
          new Chart(timeCanvas.value, {
            type: "bar",
            data: {
              labels: ["Your Avg", "Ideal Pace", "Correct Qs", "Wrong Qs"],
              datasets: [{
                label: "Seconds",
                data: [tc.avg_time_per_q, tc.ideal_time_per_q, tc.avg_correct_time, tc.avg_wrong_time],
                backgroundColor: [tk.accent, tk.muted, "#10b981", "#ef4444"],
                borderRadius: 6,
              }],
            },
            options: {
              responsive: true,
              maintainAspectRatio: false,
              scales: {
                x: { ticks: { color: tk.muted }, grid: { color: tk.border } },
                y: { ticks: { color: tk.muted }, grid: { color: tk.border } },
              },
              plugins: basePlugins,
            },
          })
        );
      }
      if (donutCanvas.value) {
        const b = charts.breakdown;
        chartInstances.push(
          new Chart(donutCanvas.value, {
            type: "doughnut",
            data: {
              labels: ["Correct", "Wrong", "Skipped"],
              datasets: [{
                data: [b.correct, b.wrong, b.skipped],
                backgroundColor: ["#10b981", "#ef4444", tk.muted],
                borderColor: "transparent",
              }],
            },
            options: { responsive: true, maintainAspectRatio: false, plugins: basePlugins },
          })
        );
      }
    }

    async function load() {
      const uid = store.user?.id;
      const cacheKey = `analytics:summary:${filterType.value}`;
      let usedSwr = false;
      if (uid && typeof localDb !== "undefined" && localDb.getSwrCache) {
        const cached = await localDb.getSwrCache(uid, cacheKey);
        if (cached && cached.hero) {
          summary.value = cached;
          store.streakDays = cached.hero.streak_days || 0;
          loading.value = false;
          usedSwr = true;
          await nextTick();
          renderCharts();
        }
      }
      if (!usedSwr) loading.value = true;
      try {
        const fresh = await api.get(`/api/analytics/summary?type=${filterType.value}`);
        summary.value = fresh;
        store.streakDays = fresh.hero.streak_days || 0;
        loading.value = false;
        if (uid && typeof localDb !== "undefined" && localDb.setSwrCache) {
          localDb.setSwrCache(uid, cacheKey, fresh).catch(() => {});
        }
        await nextTick();
        renderCharts();
      } catch (err) {
        if (!usedSwr) store.toast(err.message, "error");
        loading.value = false;
      }
    }

    function setFilter(k) {
      filterType.value = k;
      load();
    }

    async function openDeepAnalysis(attemptId) {
      try {
        deepAnalysis.value = await api.get(`/api/analytics/attempt/${attemptId}`);
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    function formatDuration(sec) {
      const hrs = Math.floor(sec / 3600);
      const mins = Math.floor((sec % 3600) / 60);
      return hrs > 0 ? `${hrs}h ${mins}m` : `${mins}m`;
    }

    function formatTime(sec) {
      const m = Math.floor(sec / 60);
      const s = sec % 60;
      return `${m}m ${s}s`;
    }

    const onThemeChange = () => renderCharts();
    const onAdminLocked = () => loadHostingCard(true);
    onMounted(() => {
      load();
      loadHostingCard();
      if (typeof window !== "undefined" && typeof window.addEventListener === "function") {
        window.addEventListener("ef-theme-change", onThemeChange);
        window.addEventListener("ef-admin-locked", onAdminLocked);
      }
    });
    onUnmounted(() => {
      destroyCharts();
      if (typeof window !== "undefined" && typeof window.removeEventListener === "function") {
        window.removeEventListener("ef-theme-change", onThemeChange);
        window.removeEventListener("ef-admin-locked", onAdminLocked);
      }
    });

    return {
      store,
      filterType,
      filterOptions,
      checklistSteps,
      checklistDoneCount,
      showChecklist,
      hideChecklist,
      loading,
      summary,
      deepAnalysis,
      hosting,
      quickExpiryDate,
      extendModalOpen,
      extendedModalDate,
      backupBadgeClass,
      backupIcon,
      backupText,
      saveQuickExpiry,
      openExtendModal,
      submitExtended,
      onBackupClick,
      unlockAndRun,
      downloadProtectedHosting,
      goalPct,
      trendCanvas,
      subjectCanvas,
      timeCanvas,
      donutCanvas,
      setFilter,
      openDeepAnalysis,
      formatDuration,
      formatTime,
      weakestFirst,
      recentSearch,
      recentSort,
      formatRecentDate,
      filteredRecentAttempts,
      deleteDashboardExam,
      expandedTopics,
      visibleTopicNodes,
      toggleTopicBranch,
    };
  },
};
if (typeof window !== "undefined") window.DashboardView = DashboardView;

