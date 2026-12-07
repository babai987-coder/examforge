/* My Arena — Student Daily Planner, Focus Timer, Subjects/Topics, Week Heatmap, Manifestation, Quick Notes & Deep Analysis */

const ArenaTimerPill = {
  props: {
    activeTimer: { type: Object, default: null },
    onStop: { type: Function, required: true },
  },
  template: `
    <div v-if="activeTimer" class="d-flex align-items-center gap-2 px-2 py-1 rounded border bg-body-tertiary">
      <span class="badge bg-danger">LIVE</span>
      <span class="ef-mono fw-semibold small" aria-live="off">{{ formattedElapsed }}</span>
      <button type="button" class="btn btn-outline-danger btn-sm py-0 px-2" @click="onStop" aria-label="Stop focus timer">
        <i class="bi bi-stop-fill" aria-hidden="true"></i> Stop
      </button>
    </div>
  `,
  setup(props) {
    const { ref, computed, watch, onMounted, onUnmounted } = Vue;
    const elapsedSec = ref(Number(props.activeTimer?.elapsed_sec || 0));
    let iv = null;

    function startTick() {
      if (iv) clearInterval(iv);
      if (!props.activeTimer) return;
      elapsedSec.value = Number(props.activeTimer.elapsed_sec || 0);
      iv = setInterval(() => {
        elapsedSec.value += 1;
      }, 1000);
    }

    watch(() => props.activeTimer?.id, () => startTick());
    onMounted(() => startTick());
    onUnmounted(() => { if (iv) clearInterval(iv); });

    const formattedElapsed = computed(() => {
      const s = Math.max(0, Number(elapsedSec.value || 0));
      const h = Math.floor(s / 3600);
      const m = Math.floor((s % 3600) / 60);
      const r = s % 60;
      const pad = (n) => String(n).padStart(2, "0");
      return h > 0 ? `${h}:${pad(m)}:${pad(r)}` : `${pad(m)}:${pad(r)}`;
    });

    return { formattedElapsed };
  },
};

const ArenaManifestTabLazy = Vue.defineAsyncComponent(() =>
  EfVendor.ensureComponent("/static/components/ArenaManifestTab.js", "ArenaManifestTab")
);
const ArenaAnalysisTabLazy = Vue.defineAsyncComponent(() =>
  EfVendor.ensureComponent("/static/components/ArenaAnalysisTab.js", "ArenaAnalysisTab")
);

const ArenaView = {
  components: {
    "arena-timer-pill": ArenaTimerPill,
    "arena-manifest-tab": ArenaManifestTabLazy,
    "arena-analysis-tab": ArenaAnalysisTabLazy,
  },
  template: `
    <div class="container-fluid px-0 pb-5" id="arenaRoot">
      <!-- Top Header -->
      <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
        <div>
          <h1 class="h3 fw-bold mb-0"><i class="bi bi-bullseye text-primary me-2" aria-hidden="true"></i>My Arena</h1>
          <p class="text-muted small mb-0">Private student workspace — only visible to you.</p>
        </div>
        <div class="d-flex flex-wrap align-items-center gap-2">
          <span class="badge ef-badge-accent"><i class="bi bi-fire me-1" aria-hidden="true"></i>{{ todaySummary.streak || 0 }}d Streak</span>
          <span v-if="outboxCount > 0" class="badge bg-warning text-dark" title="Pending offline changes">
            <i class="bi bi-cloud-upload me-1" aria-hidden="true"></i>{{ outboxCount }} queued
          </span>
          <button
            v-if="outboxCount > 0"
            type="button"
            class="btn btn-outline-primary btn-sm"
            @click="flushOutboxNow"
          >Sync Now</button>
          <arena-timer-pill :active-timer="activeTimer" :on-stop="stopTimer" />
        </div>
      </div>

      <!-- Sticky Mini Progress Bar -->
      <div class="ef-arena-sticky-bar d-flex flex-wrap align-items-center justify-content-between gap-2" aria-label="Daily progress summary">
        <div class="d-flex align-items-center gap-3 flex-grow-1" style="min-width: 210px;">
          <div class="small fw-semibold text-nowrap">
            {{ selectedDate }}: {{ todaySummary.done }}/{{ todaySummary.total }} done ({{ progressPct }}%)
          </div>
          <div class="progress flex-grow-1" style="height: 8px; max-width: 220px;" role="progressbar" :aria-valuenow="progressPct" aria-valuemin="0" aria-valuemax="100" aria-label="Today task completion">
            <div class="progress-bar bg-success" :style="{ width: progressPct + '%' }"></div>
          </div>
          <span class="badge bg-secondary-subtle text-body ef-mono d-none d-sm-inline">{{ todaySummary.focus_minutes || 0 }}m focus</span>
        </div>
        <div class="d-flex flex-wrap gap-1" role="tablist" aria-label="My Arena sections">
          <button
            v-for="t in tabs"
            :key="t.id"
            type="button"
            role="tab"
            :aria-selected="activeTab === t.id ? 'true' : 'false'"
            class="btn btn-sm"
            :class="activeTab === t.id ? 'btn-ef-primary' : 'btn-outline-secondary'"
            @click="switchTab(t.id)"
          >
            <i class="bi me-1" :class="t.icon" aria-hidden="true"></i><span>{{ t.label }}</span>
          </button>
        </div>
      </div>

      <!-- TAB 1: TODAY'S PLAN -->
      <section v-if="activeTab === 'today'" aria-label="Today's Plan">
        <!-- Rotating / Pinned Affirmation Strip -->
        <div v-if="currentAffirmation" class="ef-card mb-3 py-2 px-3 d-flex flex-wrap justify-content-between align-items-center gap-2 border-primary-subtle">
          <div class="d-flex align-items-center gap-2">
            <i class="bi bi-stars text-primary" aria-hidden="true"></i>
            <span class="fw-medium small fst-italic">"{{ currentAffirmation.text }}"</span>
          </div>
          <div class="d-flex align-items-center gap-2">
            <button type="button" class="btn btn-outline-primary btn-sm py-0 px-2" @click="repeatAffirmation(currentAffirmation)">
              Affirm ({{ currentAffirmation.repeat_count || 0 }})
            </button>
            <button v-if="affirmations.length > 1" type="button" class="btn btn-outline-secondary btn-sm py-0 px-2" @click="nextAffirmation" aria-label="Next affirmation">
              <i class="bi bi-arrow-repeat" aria-hidden="true"></i>
            </button>
          </div>
        </div>

        <!-- Date Navigation & Carry-Over -->
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
          <div class="btn-group btn-group-sm" role="group" aria-label="Date navigation">
            <button type="button" class="btn btn-outline-secondary" @click="shiftDate(-1)" title="Previous day">
              <i class="bi bi-chevron-left" aria-hidden="true"></i> Prev
            </button>
            <button type="button" class="btn btn-outline-secondary fw-semibold" @click="goToToday">{{ selectedDate === todayIso ? 'Today' : selectedDate }}</button>
            <button type="button" class="btn btn-outline-secondary" @click="shiftDate(1)" title="Next day">
              Next <i class="bi bi-chevron-right" aria-hidden="true"></i>
            </button>
          </div>

          <div class="d-flex flex-wrap gap-2">
            <button
              v-if="carryOverCount > 0"
              type="button"
              id="arenaCarryOverBtn"
              class="btn btn-outline-warning btn-sm"
              @click="carryOverYesterday"
            >
              <i class="bi bi-arrow-right-circle me-1" aria-hidden="true"></i>Carry over {{ carryOverCount }} unfinished
            </button>
            <button
              v-if="!activeTimer"
              type="button"
              class="btn btn-outline-primary btn-sm"
              @click="startTimer(null)"
            >
              <i class="bi bi-stopwatch me-1" aria-hidden="true"></i>Start Free Timer
            </button>
            <button
              type="button"
              class="btn btn-outline-secondary btn-sm"
              @click="showRoutinesPanel = !showRoutinesPanel"
            >
              <i class="bi bi-repeat me-1" aria-hidden="true"></i>Routines ({{ routines.length }})
            </button>
          </div>
        </div>

        <!-- Smart Quick-Add Composer -->
        <form @submit.prevent="addTask" class="ef-card mb-3">
          <div class="row g-2 align-items-end">
            <div class="col-12 col-lg-5">
              <label for="arenaQuickTask" class="form-label small fw-semibold mb-1">
                Quick Add Task <span class="text-muted fw-normal">(supports #Subject, 45m, !high)</span>
              </label>
              <input
                id="arenaQuickTask"
                type="text"
                class="form-control form-control-sm"
                v-model="taskDraft.title"
                maxlength="240"
                required
                placeholder="e.g. Revise Backprop #DeepLearning 45m !high"
              />
            </div>
            <div class="col-6 col-md-3 col-lg-2">
              <label for="arenaQuickSubj" class="form-label small fw-semibold mb-1">Subject</label>
              <select id="arenaQuickSubj" class="form-select form-select-sm" v-model="taskDraft.subject_id">
                <option :value="null">Auto / None</option>
                <option v-for="s in subjects" :key="s.id" :value="s.id">{{ s.name }}</option>
              </select>
            </div>
            <div class="col-3 col-md-2 col-lg-2">
              <label for="arenaQuickEst" class="form-label small fw-semibold mb-1">Est (m)</label>
              <input id="arenaQuickEst" type="number" min="1" max="600" class="form-control form-control-sm" v-model.number="taskDraft.est_minutes" placeholder="30" />
            </div>
            <div class="col-3 col-md-2 col-lg-1">
              <label for="arenaQuickPrio" class="form-label small fw-semibold mb-1">Priority</label>
              <select id="arenaQuickPrio" class="form-select form-select-sm" v-model.number="taskDraft.priority">
                <option :value="1">High</option>
                <option :value="2">Med</option>
                <option :value="3">Low</option>
              </select>
            </div>
            <div class="col-12 col-md-5 col-lg-2">
              <button type="submit" id="arenaAddTaskBtn" class="btn btn-ef-primary btn-sm w-100">
                <i class="bi bi-plus-lg me-1" aria-hidden="true"></i>Add Task
              </button>
            </div>
          </div>
        </form>

        <!-- Routines Drawer -->
        <div v-if="showRoutinesPanel" class="ef-card mb-3 border-info-subtle">
          <h2 class="h6 fw-bold mb-2"><i class="bi bi-repeat me-1 text-info" aria-hidden="true"></i>Daily &amp; Weekly Routines</h2>
          <form @submit.prevent="addRoutine" class="row g-2 align-items-end mb-3">
            <div class="col-12 col-md-4">
              <label for="rtTitle" class="form-label small fw-semibold mb-1">Routine Name</label>
              <input id="rtTitle" type="text" class="form-control form-control-sm" v-model="routineDraft.title" required maxlength="200" placeholder="e.g. Morning formula review" />
            </div>
            <div class="col-6 col-md-3">
              <label for="rtFreq" class="form-label small fw-semibold mb-1">Schedule</label>
              <select id="rtFreq" class="form-select form-select-sm" v-model="routineDraft.recurrence">
                <option value="daily">Daily</option>
                <option value="weekdays">Weekdays (Mon–Fri)</option>
                <option value="custom">Custom Days</option>
              </select>
            </div>
            <div class="col-6 col-md-2">
              <label for="rtMins" class="form-label small fw-semibold mb-1">Minutes</label>
              <input id="rtMins" type="number" min="1" max="240" class="form-control form-control-sm" v-model.number="routineDraft.est_minutes" />
            </div>
            <div class="col-12 col-md-3">
              <button type="submit" class="btn btn-outline-primary btn-sm w-100">Save Routine</button>
            </div>
          </form>
          <div v-if="routines.length === 0" class="small text-muted">No active routines yet.</div>
          <div v-else class="d-flex flex-column gap-1">
            <div v-for="rt in routines" :key="rt.id" class="d-flex justify-content-between align-items-center py-1 border-bottom small">
              <div>
                <span class="fw-semibold">{{ rt.title }}</span>
                <span class="badge bg-body-secondary text-body ms-2">{{ rt.recurrence }} · {{ rt.est_minutes }}m</span>
              </div>
              <button type="button" class="btn btn-outline-danger btn-sm py-0 px-2" @click="deleteRoutine(rt)" aria-label="Delete routine">
                <i class="bi bi-trash" aria-hidden="true"></i>
              </button>
            </div>
          </div>
        </div>

        <!-- Task List -->
        <div v-if="loadingToday" class="ef-card d-flex align-items-center justify-content-center" style="min-height: 220px;">
          <div class="spinner-border text-primary spinner-border-sm" role="status"><span class="visually-hidden">Loading tasks...</span></div>
        </div>
        <div v-else-if="tasks.length === 0" class="ef-card text-center py-4">
          <i class="bi bi-check2-circle fs-2 text-muted d-block mb-1" aria-hidden="true"></i>
          <div class="fw-semibold">No tasks planned for {{ selectedDate }}</div>
          <p class="small text-muted mb-0">Add one above with optional <code>#Subject</code>, <code>30m</code>, or <code>!high</code> tags.</p>
        </div>
        <div v-else class="d-flex flex-column gap-2" id="arenaTaskList">
          <div
            v-for="(tk, idx) in visibleTasks"
            :key="tk.id"
            class="ef-arena-task-row d-flex flex-wrap justify-content-between align-items-center gap-2"
            :class="{ 'is-done': tk.status === 'done' }"
          >
            <div class="d-flex align-items-start gap-2 flex-grow-1">
              <input
                type="checkbox"
                class="form-check-input mt-1"
                :id="'taskChk-' + tk.id"
                :checked="tk.status === 'done'"
                :aria-label="'Mark ' + tk.title + ' done'"
                @change="toggleTaskDone(tk)"
              />
              <div>
                <label :for="'taskChk-' + tk.id" class="fw-medium d-block" :class="{ 'text-decoration-line-through text-muted': tk.status === 'done' }">
                  {{ tk.title }}
                </label>
                <div class="d-flex flex-wrap align-items-center gap-1 mt-1">
                  <span v-if="subjectById(tk.subject_id)" class="badge border" :style="{ borderColor: subjectById(tk.subject_id).color, color: 'inherit' }">
                    {{ subjectById(tk.subject_id).name }}
                  </span>
                  <span class="badge" :class="priorityBadgeClass(tk.priority)">{{ priorityLabel(tk.priority) }}</span>
                  <span v-if="tk.est_minutes" class="badge bg-body-secondary text-body">Est {{ tk.est_minutes }}m</span>
                  <span v-if="tk.actual_minutes" class="badge bg-success-subtle text-success">{{ tk.actual_minutes }}m logged</span>
                  <span v-if="tk.routine_id" class="badge bg-info-subtle text-info-emphasis">Routine</span>
                  <span v-if="tk.carry_over_count > 0" class="badge bg-warning-subtle text-warning-emphasis">Carried x{{ tk.carry_over_count }}</span>
                </div>
              </div>
            </div>

            <div class="d-flex align-items-center gap-1">
              <button type="button" class="btn btn-outline-secondary btn-sm py-0 px-2" :disabled="idx === 0" @click="moveTask(idx, -1)" :aria-label="'Move ' + tk.title + ' up'">
                <i class="bi bi-arrow-up" aria-hidden="true"></i>
              </button>
              <button type="button" class="btn btn-outline-secondary btn-sm py-0 px-2" :disabled="idx === tasks.length - 1" @click="moveTask(idx, 1)" :aria-label="'Move ' + tk.title + ' down'">
                <i class="bi bi-arrow-down" aria-hidden="true"></i>
              </button>
              <button
                v-if="activeTimer && activeTimer.task_id === tk.id"
                type="button"
                class="btn btn-danger btn-sm py-0 px-2"
                @click="stopTimer"
              >
                <i class="bi bi-stop-circle me-1" aria-hidden="true"></i>Stop
              </button>
              <button
                v-else
                type="button"
                class="btn btn-outline-primary btn-sm py-0 px-2"
                @click="startTimer(tk)"
                :aria-label="'Start focus timer for ' + tk.title"
              >
                <i class="bi bi-play-circle" aria-hidden="true"></i>
              </button>
              <button type="button" class="btn btn-outline-secondary btn-sm py-0 px-2" @click="logQuickMinutes(tk, 25)" title="Log +25m focus session">+25m</button>
              <button type="button" class="btn btn-outline-danger btn-sm py-0 px-2" @click="deleteTask(tk)" :aria-label="'Delete ' + tk.title">
                <i class="bi bi-trash" aria-hidden="true"></i>
              </button>
            </div>
          </div>
          <div v-if="tasks.length > taskVisibleLimit" class="text-center pt-1">
            <button type="button" class="btn btn-outline-secondary btn-sm" @click="taskVisibleLimit += 40">
              Show more tasks ({{ tasks.length - taskVisibleLimit }} remaining)
            </button>
          </div>
        </div>
      </section>

      <!-- TAB 2: SUBJECTS & TOPICS -->
      <section v-else-if="activeTab === 'subjects'" aria-label="Subjects and Topics">
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
          <h2 class="h5 fw-bold mb-0">Subjects &amp; Topic Mastery</h2>
          <button type="button" id="arenaImportTestsBtn" class="btn btn-outline-primary btn-sm" @click="importFromTests" :disabled="importingSubjects">
            <i class="bi bi-download me-1" aria-hidden="true"></i>{{ importingSubjects ? 'Importing...' : 'Import from My Tests' }}
          </button>
        </div>

        <!-- Add Subject Form -->
        <form @submit.prevent="addSubject" class="ef-card mb-3">
          <div class="row g-2 align-items-end">
            <div class="col-12 col-md-5">
              <label for="newSubjName" class="form-label small fw-semibold mb-1">New Subject</label>
              <input id="newSubjName" type="text" class="form-control form-control-sm" v-model="subjectDraft.name" required maxlength="100" placeholder="e.g. Deep Learning" />
            </div>
            <div class="col-6 col-md-3">
              <label for="newSubjColor" class="form-label small fw-semibold mb-1">Color</label>
              <input id="newSubjColor" type="color" class="form-control form-control-sm form-control-color w-100" v-model="subjectDraft.color" />
            </div>
            <div class="col-6 col-md-4">
              <button type="submit" id="arenaAddSubjectBtn" class="btn btn-ef-primary btn-sm w-100">Add Subject</button>
            </div>
          </div>
        </form>

        <div v-if="subjects.length === 0" class="ef-card text-center py-4">
          <p class="text-muted mb-2">No subjects added yet.</p>
          <button type="button" class="btn btn-outline-primary btn-sm" @click="importFromTests">Auto-Import from Your Tests</button>
        </div>

        <div class="row g-3" v-else>
          <div class="col-12 col-lg-6" v-for="s in subjects" :key="s.id">
            <div class="ef-card h-100">
              <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2 pb-2 border-bottom">
                <div class="d-flex align-items-center gap-2">
                  <span class="rounded-circle d-inline-block" :style="{ width: '12px', height: '12px', backgroundColor: s.color }"></span>
                  <h3 class="h6 fw-bold mb-0">{{ s.name }}</h3>
                </div>
                <div class="d-flex flex-wrap align-items-center gap-1">
                  <span v-if="s.test_accuracy_pct !== null && s.test_accuracy_pct !== undefined" class="badge bg-primary-subtle text-primary-emphasis">
                    {{ s.test_accuracy_pct }}% test accuracy
                  </span>
                  <router-link v-if="s.unresolved_errors > 0" :to="'/errors'" class="badge bg-danger-subtle text-danger-emphasis text-decoration-none">
                    {{ s.unresolved_errors }} open errors
                  </router-link>
                  <button type="button" class="btn btn-outline-danger btn-sm py-0 px-2" @click="deleteSubject(s)" :aria-label="'Delete subject ' + s.name">
                    <i class="bi bi-trash" aria-hidden="true"></i>
                  </button>
                </div>
              </div>

              <!-- Topic List -->
              <div class="d-flex flex-column gap-2 mb-3">
                <div v-if="!s.topics || s.topics.length === 0" class="small text-muted">No topics yet.</div>
                <div v-for="tp in (s.topics || [])" :key="tp.id" class="p-2 rounded border d-flex flex-wrap justify-content-between align-items-center gap-2 small">
                  <div>
                    <span class="fw-semibold">{{ tp.name }}</span>
                    <span class="text-muted ms-2">Confidence: {{ tp.confidence }}/5</span>
                  </div>
                  <div class="d-flex align-items-center gap-1">
                    <select :aria-label="'Status for ' + tp.name" class="form-select form-select-sm py-0" style="width: auto;" v-model="tp.status" @change="updateTopic(tp)">
                      <option value="not_started">Not Started</option>
                      <option value="in_progress">In Progress</option>
                      <option value="mastered">Mastered</option>
                      <option value="needs_review">Needs Review</option>
                    </select>
                    <select :aria-label="'Confidence for ' + tp.name" class="form-select form-select-sm py-0" style="width: auto;" v-model.number="tp.confidence" @change="updateTopic(tp)">
                      <option v-for="n in 5" :key="n" :value="n">{{ n }}★</option>
                    </select>
                    <button type="button" class="btn btn-outline-danger btn-sm py-0 px-1" @click="deleteTopic(s, tp)" :aria-label="'Delete topic ' + tp.name">
                      <i class="bi bi-x" aria-hidden="true"></i>
                    </button>
                  </div>
                </div>
              </div>

              <!-- Quick Add Topic inside Subject -->
              <form @submit.prevent="addTopic(s.id)" class="d-flex gap-2">
                <input
                  type="text"
                  class="form-control form-control-sm"
                  v-model="topicDrafts[s.id]"
                  :aria-label="'Add topic under ' + s.name"
                  placeholder="Add topic (e.g. Backpropagation)"
                  required
                />
                <button type="submit" class="btn btn-outline-primary btn-sm text-nowrap">Add Topic</button>
              </form>
            </div>
          </div>
        </div>
      </section>

      <!-- TAB 3: WEEK & 90-DAY HEATMAP -->
      <section v-else-if="activeTab === 'week'" aria-label="Week and Consistency Heatmap">
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
          <div class="btn-group btn-group-sm" role="group" aria-label="Week navigation">
            <button type="button" class="btn btn-outline-secondary" @click="shiftWeek(-7)">Prev Week</button>
            <button type="button" class="btn btn-outline-secondary fw-semibold" @click="loadWeek(null)">This Week</button>
            <button type="button" class="btn btn-outline-secondary" @click="shiftWeek(7)">Next Week</button>
          </div>
          <button type="button" id="arenaPlanTomorrowBtn" class="btn btn-ef-primary btn-sm" @click="jumpToTomorrow">
            <i class="bi bi-calendar-plus me-1" aria-hidden="true"></i>Plan Tomorrow
          </button>
        </div>

        <div class="row g-2 mb-4" id="arenaWeekStrip">
          <div class="col-12 col-sm-6 col-md-4 col-xl" v-for="d in weekDays" :key="d.date">
            <div class="ef-arena-day-card h-100" :class="{ 'is-today': d.date === weekToday }" @click="openDayInToday(d.date)">
              <div class="d-flex justify-content-between align-items-center mb-1">
                <strong class="small">{{ formatWeekday(d.date) }}</strong>
                <span class="badge bg-body-secondary text-body">{{ d.done }}/{{ d.total }}</span>
              </div>
              <div class="small text-muted mb-2">{{ d.date }} · {{ d.focus_minutes }}m</div>
              <div class="d-flex flex-column gap-1">
                <div v-for="tk in d.tasks.slice(0, 3)" :key="tk.id" class="small text-truncate">
                  <i class="bi me-1" :class="tk.status === 'done' ? 'bi-check-square-fill text-success' : 'bi-square text-muted'" aria-hidden="true"></i>{{ tk.title }}
                </div>
                <div v-if="d.tasks.length > 3" class="small text-muted">+{{ d.tasks.length - 3 }} more</div>
              </div>
            </div>
          </div>
        </div>

        <div class="ef-card">
          <div class="d-flex justify-content-between align-items-center mb-2">
            <h2 class="h6 fw-bold mb-0">90-Day Study Consistency Heatmap</h2>
            <span class="small text-muted">Tasks &amp; focus sessions in your timezone</span>
          </div>
          <div class="ef-arena-heatmap" role="region" aria-label="90-day study consistency grid">
            <div v-for="(col, cIdx) in heatmapCols" :key="cIdx" class="ef-arena-hm-col">
              <button
                type="button"
                v-for="cell in col"
                :key="cell.date"
                class="ef-arena-hm-cell p-0"
                :class="heatmapLevelClass(cell)"
                :title="cell.date + ': ' + cell.tasks_done + ' tasks, ' + cell.focus_minutes + 'm'"
                :aria-label="cell.date + ': ' + cell.tasks_done + ' tasks, ' + cell.focus_minutes + ' minutes'"
                @click="openDayInToday(cell.date)"
              ></button>
            </div>
          </div>
        </div>
      </section>

      <!-- TAB 4: MANIFESTATION & DAILY QUICK NOTE -->
      <section v-else-if="activeTab === 'manifest'" aria-label="Manifestation and Daily Quick Notes">
        <arena-manifest-tab
          :user-id="store.user ? store.user.id : null"
          :today-iso="todayIso"
          :selected-date="selectedDate"
          @affirmation-updated="loadToday(selectedDate)"
          @outbox-changed="refreshOutboxCount"
        />
      </section>

      <!-- TAB 5: DEEP ANALYSIS & PROGRESS CARD -->
      <section v-else-if="activeTab === 'analysis'" aria-label="Deep Analysis and Progress Card">
        <arena-analysis-tab :user-id="store.user ? store.user.id : null" />
      </section>

      <!-- Floating Jump Chip -->
      <button
        type="button"
        class="btn btn-ef-primary btn-sm ef-arena-jump-chip px-3 py-2"
        @click="scrollToTop"
        aria-label="Jump to top of My Arena"
      >
        <i class="bi bi-arrow-up-circle me-1" aria-hidden="true"></i>Top
      </button>
    </div>
  `,
  setup() {
    const { ref, reactive, computed, onMounted, onUnmounted } = Vue;

    const tabs = [
      { id: "today", label: "Today", icon: "bi-check2-circle" },
      { id: "subjects", label: "Subjects", icon: "bi-diagram-3" },
      { id: "week", label: "Week", icon: "bi-calendar3" },
      { id: "manifest", label: "Manifest & Notes", icon: "bi-stars" },
      { id: "analysis", label: "Analysis", icon: "bi-graph-up" },
    ];
    const activeTab = ref("today");
    const todayIso = ref(new Date().toISOString().slice(0, 10));
    const selectedDate = ref(todayIso.value);
    const loadingToday = ref(true);

    const tasks = ref([]);
    const subjects = ref([]);
    const routines = ref([]);
    const affirmations = ref([]);
    const affIdx = ref(0);
    const activeTimer = ref(null);
    const carryOverCount = ref(0);
    const todaySummary = ref({ done: 0, total: 0, est_minutes: 0, focus_minutes: 0, streak: 0 });
    const outboxCount = ref(0);
    const showRoutinesPanel = ref(false);
    const importingSubjects = ref(false);

    const taskDraft = reactive({ title: "", subject_id: null, est_minutes: null, priority: 2 });
    const routineDraft = reactive({ title: "", recurrence: "daily", est_minutes: 30 });
    const subjectDraft = reactive({ name: "", color: "#4f46e5" });
    const topicDrafts = reactive({});

    const weekDays = ref([]);
    const weekStart = ref("");
    const weekToday = ref("");
    const heatmap = ref([]);
    const taskVisibleLimit = ref(40);
    const visibleTasks = computed(() => tasks.value.slice(0, taskVisibleLimit.value));

    const progressPct = computed(() => {
      const tot = Number(todaySummary.value.total || 0);
      const dn = Number(todaySummary.value.done || 0);
      return tot > 0 ? Math.round((dn / tot) * 100) : 0;
    });
    const currentAffirmation = computed(() => affirmations.value.length ? affirmations.value[affIdx.value % affirmations.value.length] : null);

    const heatmapCols = computed(() => {
      const cols = [];
      for (let i = 0; i < heatmap.value.length; i += 7) {
        cols.push(heatmap.value.slice(i, i + 7));
      }
      return cols;
    });

    function subjectById(sid) {
      return subjects.value.find((s) => s.id === sid) || null;
    }

    function priorityLabel(p) {
      return p === 1 ? "High" : (p === 3 ? "Low" : "Med");
    }

    function priorityBadgeClass(p) {
      if (p === 1) return "bg-danger-subtle text-danger-emphasis";
      if (p === 3) return "bg-secondary-subtle text-body";
      return "bg-warning-subtle text-warning-emphasis";
    }

    async function refreshOutboxCount() {
      if (store.user?.id && typeof localDb !== "undefined" && localDb.getArenaOutbox) {
        const q = await localDb.getArenaOutbox(store.user.id);
        outboxCount.value = q.length;
      }
    }

    async function flushOutboxNow() {
      if (!store.user?.id || typeof localDb === "undefined" || !localDb.flushArenaOutbox) return;
      const res = await localDb.flushArenaOutbox(store.user.id);
      await refreshOutboxCount();
      if (res.flushed > 0) {
        store.toast(`Synced ${res.flushed} offline Arena change(s).`, "success");
        await loadToday(selectedDate.value);
      }
    }

    function applyTodayPayload(res) {
      if (!res) return;
      todayIso.value = res.today || todayIso.value;
      if (!selectedDate.value) selectedDate.value = todayIso.value;
      tasks.value = res.tasks || [];
      subjects.value = res.subjects || [];
      routines.value = res.routines || [];
      affirmations.value = res.affirmations || [];
      activeTimer.value = res.active_timer || null;
      carryOverCount.value = Number(res.carry_over_available || 0);
      todaySummary.value = res.summary || { done: 0, total: 0, est_minutes: 0, focus_minutes: 0, streak: 0 };
      store.arenaSummary = {
        today_done: todaySummary.value.done,
        today_total: todaySummary.value.total,
        streak: todaySummary.value.streak,
        active_timer: activeTimer.value,
      };
    }

    async function loadToday(targetDate) {
      const d = targetDate || selectedDate.value;
      taskVisibleLimit.value = 40;
      const uid = store.user?.id;
      const ck = `arena:today:${d}`;
      let usedSwr = false;
      if (uid && typeof localDb !== "undefined" && localDb.getSwrCache) {
        const cached = await localDb.getSwrCache(uid, ck);
        if (cached && Array.isArray(cached.tasks)) {
          applyTodayPayload(cached);
          loadingToday.value = false;
          usedSwr = true;
        }
      }
      if (!usedSwr) loadingToday.value = true;
      try {
        const res = await api.get(`/api/arena/today?date=${encodeURIComponent(d)}`);
        selectedDate.value = res.date;
        applyTodayPayload(res);
        if (uid && typeof localDb !== "undefined" && localDb.setSwrCache) {
          localDb.setSwrCache(uid, ck, res).catch(() => {});
        }
      } catch (err) {
        if (!usedSwr) store.toast(err.message, "error");
      } finally {
        loadingToday.value = false;
      }
      await refreshOutboxCount();
    }

    async function addTask() {
      const rawTitle = (taskDraft.title || "").trim();
      if (!rawTitle) return;
      const payload = {
        title: rawTitle,
        date: selectedDate.value,
        subject_id: taskDraft.subject_id,
        est_minutes: taskDraft.est_minutes || null,
        priority: taskDraft.priority || 2,
        smart_parse: true,
      };
      taskDraft.title = "";
      taskDraft.est_minutes = null;
      try {
        const res = await api.post("/api/arena/tasks", payload);
        tasks.value.push(res.task);
        todaySummary.value.total += 1;
      } catch (err) {
        if (typeof navigator !== "undefined" && !navigator.onLine && store.user?.id && typeof localDb !== "undefined") {
          const tempId = -Date.now();
          tasks.value.push({ id: tempId, ...payload, status: "todo", carry_over_count: 0 });
          todaySummary.value.total += 1;
          await localDb.enqueueArenaOp(store.user.id, { kind: "task_create", payload });
          await refreshOutboxCount();
          store.toast("Saved offline — will sync when reconnected.", "info");
        } else {
          store.toast(err.message, "error");
        }
      }
    }

    async function toggleTaskDone(tk) {
      const nextStatus = tk.status === "done" ? "todo" : "done";
      const prev = tk.status;
      tk.status = nextStatus;
      todaySummary.value.done += nextStatus === "done" ? 1 : -1;
      try {
        if (tk.id > 0) {
          await api.patch(`/api/arena/tasks/${tk.id}`, { status: nextStatus });
        }
      } catch (err) {
        if (typeof navigator !== "undefined" && !navigator.onLine && store.user?.id && typeof localDb !== "undefined" && tk.id > 0) {
          await localDb.enqueueArenaOp(store.user.id, { kind: "task_patch", target_id: tk.id, payload: { status: nextStatus } });
          await refreshOutboxCount();
        } else {
          tk.status = prev;
          todaySummary.value.done += nextStatus === "done" ? -1 : 1;
          store.toast(err.message, "error");
        }
      }
    }

    async function moveTask(idx, delta) {
      const targetIdx = idx + delta;
      if (targetIdx < 0 || targetIdx >= tasks.value.length) return;
      const arr = [...tasks.value];
      const [item] = arr.splice(idx, 1);
      arr.splice(targetIdx, 0, item);
      tasks.value = arr;
      try {
        await api.post("/api/arena/tasks/reorder", { ordered_ids: arr.map((t) => t.id).filter((id) => id > 0) });
      } catch (_) {}
    }

    async function deleteTask(tk) {
      const idx = tasks.value.findIndex((x) => x.id === tk.id);
      if (idx >= 0) tasks.value.splice(idx, 1);
      try {
        if (tk.id > 0) await api.delete(`/api/arena/tasks/${tk.id}`);
        await loadToday(selectedDate.value);
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function carryOverYesterday() {
      try {
        const res = await api.post("/api/arena/tasks/carry-over", { to_date: selectedDate.value });
        store.toast(`Carried over ${res.moved_count || 0} task(s).`, "success");
        await loadToday(selectedDate.value);
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function addRoutine() {
      if (!routineDraft.title.trim()) return;
      try {
        await api.post("/api/arena/routines", {
          title: routineDraft.title.trim(),
          recurrence: routineDraft.recurrence,
          est_minutes: routineDraft.est_minutes || 30,
        });
        routineDraft.title = "";
        await loadToday(selectedDate.value);
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function deleteRoutine(rt) {
      try {
        await api.delete(`/api/arena/routines/${rt.id}`);
        await loadToday(selectedDate.value);
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function startTimer(tk) {
      try {
        const res = await api.post("/api/arena/timer/start", { task_id: tk ? tk.id : null, source: "timer" });
        activeTimer.value = res.timer;
        if (tk && tk.status === "todo") tk.status = "doing";
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function stopTimer() {
      try {
        await api.post("/api/arena/timer/stop", {});
        activeTimer.value = null;
        await loadToday(selectedDate.value);
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function logQuickMinutes(tk, mins) {
      try {
        await api.post("/api/arena/timelogs", { task_id: tk.id, minutes: mins, source: "pomodoro", local_date: selectedDate.value });
        store.toast(`Logged +${mins}m on "${tk.title}".`, "success");
        await loadToday(selectedDate.value);
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function loadSubjects() {
      try {
        const res = await api.get("/api/arena/subjects");
        subjects.value = res.subjects || [];
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function importFromTests() {
      importingSubjects.value = true;
      try {
        const res = await api.post("/api/arena/subjects/import-from-tests", {});
        store.toast(`Imported ${res.added_subjects} subject(s) and ${res.added_topics} topic(s).`, "success");
        await loadSubjects();
      } catch (err) {
        store.toast(err.message, "error");
      } finally {
        importingSubjects.value = false;
      }
    }

    async function addSubject() {
      if (!subjectDraft.name.trim()) return;
      try {
        await api.post("/api/arena/subjects", { name: subjectDraft.name.trim(), color: subjectDraft.color });
        subjectDraft.name = "";
        await loadSubjects();
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function deleteSubject(s) {
      try {
        await api.delete(`/api/arena/subjects/${s.id}`);
        await loadSubjects();
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function addTopic(sid) {
      const name = (topicDrafts[sid] || "").trim();
      if (!name) return;
      try {
        await api.post("/api/arena/topics", { subject_id: sid, name });
        topicDrafts[sid] = "";
        await loadSubjects();
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function updateTopic(tp) {
      try {
        await api.patch(`/api/arena/topics/${tp.id}`, { status: tp.status, confidence: tp.confidence });
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function deleteTopic(s, tp) {
      try {
        await api.delete(`/api/arena/topics/${tp.id}`);
        s.topics = (s.topics || []).filter((x) => x.id !== tp.id);
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function loadWeek(startStr) {
      try {
        const q = startStr ? `?start=${encodeURIComponent(startStr)}` : "";
        const res = await api.get(`/api/arena/week${q}`);
        weekStart.value = res.start;
        weekToday.value = res.today;
        weekDays.value = res.days || [];
        heatmap.value = res.heatmap || [];
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    function shiftDate(deltaDays) {
      const dt = new Date(selectedDate.value + "T00:00:00Z");
      dt.setUTCDate(dt.getUTCDate() + deltaDays);
      selectedDate.value = dt.toISOString().slice(0, 10);
      loadToday(selectedDate.value);
    }

    function goToToday() {
      selectedDate.value = todayIso.value;
      loadToday(selectedDate.value);
    }

    function shiftWeek(deltaDays) {
      const base = weekStart.value || todayIso.value;
      const dt = new Date(base + "T00:00:00Z");
      dt.setUTCDate(dt.getUTCDate() + deltaDays);
      loadWeek(dt.toISOString().slice(0, 10));
    }

    function openDayInToday(dStr) {
      selectedDate.value = dStr;
      activeTab.value = "today";
      loadToday(dStr);
    }

    function jumpToTomorrow() {
      const dt = new Date((todayIso.value || new Date().toISOString().slice(0, 10)) + "T00:00:00Z");
      dt.setUTCDate(dt.getUTCDate() + 1);
      openDayInToday(dt.toISOString().slice(0, 10));
    }

    function formatWeekday(dStr) {
      try {
        const dt = new Date(dStr + "T00:00:00Z");
        return dt.toLocaleDateString("en-US", { weekday: "short", timeZone: "UTC" });
      } catch (_) {
        return dStr;
      }
    }

    function heatmapLevelClass(cell) {
      const score = Number(cell.tasks_done || 0) * 15 + Number(cell.focus_minutes || 0);
      if (score <= 0) return "";
      if (score < 30) return "ef-arena-hm-l1";
      if (score < 60) return "ef-arena-hm-l2";
      if (score < 120) return "ef-arena-hm-l3";
      return "ef-arena-hm-l4";
    }

    async function repeatAffirmation(aff) {
      try {
        const res = await api.post(`/api/arena/affirmations/${aff.id}/repeat`, {});
        Object.assign(aff, res.affirmation);
      } catch (_) {}
    }

    function nextAffirmation() {
      affIdx.value += 1;
    }

    function switchTab(id) {
      activeTab.value = id;
      if (id === "subjects") loadSubjects();
      else if (id === "week") loadWeek(weekStart.value || null);
      else if (id === "today") loadToday(selectedDate.value);
    }

    function scrollToTop() {
      window.scrollTo({ top: 0, behavior: "smooth" });
    }

    const onArenaSynced = async () => {
      await refreshOutboxCount();
      await loadToday(selectedDate.value);
    };

    onMounted(async () => {
      if (typeof window !== "undefined" && typeof window.addEventListener === "function") {
        window.addEventListener("ef-arena-synced", onArenaSynced);
      }
      if (store.user?.id && typeof localDb !== "undefined" && localDb.flushArenaOutbox && navigator.onLine) {
        await localDb.flushArenaOutbox(store.user.id);
      }
      await loadToday(selectedDate.value);
    });

    onUnmounted(() => {
      if (typeof window !== "undefined" && typeof window.removeEventListener === "function") {
        window.removeEventListener("ef-arena-synced", onArenaSynced);
      }
    });

    return {
      store,
      tabs,
      activeTab,
      switchTab,
      todayIso,
      selectedDate,
      loadingToday,
      tasks,
      taskVisibleLimit,
      visibleTasks,
      subjects,
      routines,
      affirmations,
      currentAffirmation,
      activeTimer,
      carryOverCount,
      todaySummary,
      progressPct,
      outboxCount,
      flushOutboxNow,
      showRoutinesPanel,
      importingSubjects,
      taskDraft,
      routineDraft,
      subjectDraft,
      topicDrafts,
      weekDays,
      weekToday,
      heatmapCols,
      subjectById,
      priorityLabel,
      priorityBadgeClass,
      addTask,
      toggleTaskDone,
      moveTask,
      deleteTask,
      carryOverYesterday,
      addRoutine,
      deleteRoutine,
      startTimer,
      stopTimer,
      logQuickMinutes,
      importFromTests,
      addSubject,
      deleteSubject,
      addTopic,
      updateTopic,
      deleteTopic,
      shiftDate,
      goToToday,
      loadWeek,
      shiftWeek,
      openDayInToday,
      jumpToTomorrow,
      formatWeekday,
      heatmapLevelClass,
      repeatAffirmation,
      nextAffirmation,
      refreshOutboxCount,
      loadToday,
      scrollToTop,
    };
  },
};
if (typeof window !== "undefined") window.ArenaView = ArenaView;
