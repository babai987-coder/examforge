/* My Arena — Calm Study Companion (Prompt 21 Part 2 Redesign) */

const ArenaTimerPill = {
  props: {
    activeTimer: { type: Object, default: null },
    onStop: { type: Function, required: true },
  },
  template: `
    <div v-if="activeTimer" class="d-inline-flex align-items-center gap-2 px-3 py-1 rounded-pill border bg-body-tertiary">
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
      iv = setInterval(() => { elapsedSec.value += 1; }, 1000);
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
    <div id="arenaRoot" class="pb-5">
      <!-- Calm Companion Header -->
      <div class="d-flex flex-wrap justify-content-between align-items-start gap-3 mb-3">
        <div>
          <div class="d-flex align-items-center gap-2">
            <h1 class="ef-h1 mb-0">{{ greetingText }}</h1>
            <div class="position-relative">
              <button
                type="button"
                class="btn btn-sm ef-ghost-btn px-2"
                :aria-expanded="helpOpen ? 'true' : 'false'"
                aria-label="How My Arena works"
                title="How My Arena works"
                @click="helpOpen = !helpOpen"
              >
                <i class="bi bi-question-circle" aria-hidden="true"></i>
              </button>
              <div v-if="helpOpen" class="ef-popover-card p-3" role="status">
                <div class="d-flex justify-content-between align-items-start gap-2">
                  <p class="small mb-0">Plan focus tasks with #Subject 30m tags, track study sessions, reflect in Notes, and review trends privately.</p>
                  <button type="button" class="btn-close" aria-label="Close tip" @click="helpOpen = false"></button>
                </div>
              </div>
            </div>
          </div>
          <p class="ef-subtitle mb-1">
            {{ selectedDate === todayIso ? 'Today' : selectedDate }} &middot; {{ tasksLeftText }}
          </p>
          <p v-if="currentAffirmation" class="ef-text-secondary fst-italic mb-0 d-flex flex-wrap align-items-center gap-2">
            <span>"{{ currentAffirmation.text }}"</span>
            <button type="button" class="btn btn-sm ef-ghost-btn py-0 px-2" @click="repeatAffirmation(currentAffirmation)">
              <i class="bi bi-heart me-1" aria-hidden="true"></i>Affirm ({{ currentAffirmation.repeat_count || 0 }})
            </button>
            <button v-if="affirmations.length > 1" type="button" class="btn btn-sm ef-ghost-btn py-0 px-1" @click="nextAffirmation" aria-label="Next affirmation">
              <i class="bi bi-arrow-repeat" aria-hidden="true"></i>
            </button>
          </p>
        </div>

        <div class="d-flex flex-wrap align-items-center gap-3">
          <ef-stat-chip icon="bi-fire" tone="warning" :value="(todaySummary.streak || 0) + 'd'" label="streak" />
          <div class="d-flex align-items-center gap-2">
            <ef-progress-ring :percent="progressPct" :size="52" :stroke="5" :label="todaySummary.done + '/' + todaySummary.total" />
            <div class="ef-text-secondary ef-tabular">
              <div class="fw-semibold text-body">{{ todaySummary.done }} of {{ todaySummary.total }} done</div>
              <div>{{ todaySummary.focus_minutes || 0 }}m focus</div>
            </div>
          </div>
          <span v-if="outboxCount > 0" class="badge bg-warning text-dark">
            {{ outboxCount }} queued
          </span>
          <button v-if="outboxCount > 0" type="button" class="btn btn-outline-primary btn-sm" @click="flushOutboxNow">Sync Now</button>
          <arena-timer-pill :active-timer="activeTimer" :on-stop="stopTimer" />
        </div>
      </div>

      <!-- Dismissible First-Visit 3-Step Coach Marks -->
      <div v-if="coachStep > 0" class="ef-card mb-3 border-primary-subtle py-2 px-3 d-flex flex-wrap justify-content-between align-items-center gap-2" role="region" aria-label="Quick Arena guide">
        <div class="small">
          <span class="badge ef-badge-accent me-2">Tip {{ coachStep }} of 3</span>
          <span v-if="coachStep === 1">Type a quick task like <code>Revise Optics 30m #Physics</code> to schedule &amp; tag it automatically.</span>
          <span v-else-if="coachStep === 2">Switch to <strong>Subjects</strong> &amp; <strong>Manifest</strong> to track goals and calm affirmations.</span>
          <span v-else>Reflect daily in <strong>Notes</strong> or inspect 10 study charts inside <strong>Progress</strong>.</span>
        </div>
        <div class="d-flex gap-2">
          <button v-if="coachStep < 3" type="button" class="btn btn-outline-primary btn-sm" @click="coachStep++">Next</button>
          <button type="button" class="btn btn-outline-secondary btn-sm" @click="dismissCoach">Got it</button>
        </div>
      </div>

      <!-- Light Non-Clipping Sticky Section Tabs -->
      <div class="ef-arena-tabs-bar">
        <ef-tabs :items="tabs" :model-value="activeTab" @update:modelValue="switchTab" aria-label="My Arena sections" />
      </div>

      <!-- TAB 1: TODAY -->
      <section v-if="activeTab === 'today'" class="ef-arena-section" aria-label="Today's Plan">
        <ef-section-card title="Today's Plan" description="Keep today focused with one quick task line and a live study timer.">
          <template #header-actions>
            <button
              v-if="carryOverCount > 0"
              type="button"
              id="arenaCarryOverBtn"
              class="btn btn-outline-warning btn-sm"
              @click="carryOverYesterday"
            >
              <i class="bi bi-arrow-right-circle me-1" aria-hidden="true"></i>Carry over {{ carryOverCount }} unfinished
            </button>
            <button v-if="!activeTimer" type="button" class="btn btn-outline-primary btn-sm" @click="startTimer(null)">
              <i class="bi bi-stopwatch me-1" aria-hidden="true"></i>Start Free Timer
            </button>
            <button type="button" class="btn btn-outline-secondary btn-sm" @click="routinesSheetOpen = true">
              <i class="bi bi-repeat me-1" aria-hidden="true"></i>Manage Routines ({{ routines.length }})
            </button>
            <button type="button" class="btn btn-outline-secondary btn-sm" @click="dateSheetOpen = true" :aria-label="(selectedDate === todayIso ? 'Today' : selectedDate) + ' — Change planned date'">
              <i class="bi bi-calendar3 me-1" aria-hidden="true"></i>{{ selectedDate === todayIso ? 'Today' : selectedDate }}
            </button>
          </template>

          <!-- Clean Quick-Add Line First -->
          <form @submit.prevent="addTask" class="mb-3">
            <div class="d-flex flex-wrap gap-2 align-items-center">
              <label for="arenaQuickTask" class="visually-hidden">Quick Add Task</label>
              <input
                id="arenaQuickTask"
                type="text"
                class="form-control flex-grow-1"
                style="min-width: 220px;"
                v-model="taskDraft.title"
                maxlength="240"
                required
                placeholder="Type a task, e.g. Solve lenses #Physics 45m !high"
              />
              <button type="submit" id="arenaAddTaskBtn" class="btn btn-ef-primary">
                <i class="bi bi-plus-lg me-1" aria-hidden="true"></i>Add Task
              </button>
            </div>
            <ef-disclosure label="More options (subject, time, priority)" class="mt-2">
              <div class="row g-2">
                <div class="col-12 col-sm-5">
                  <label for="arenaTaskSubj" class="form-label ef-text-secondary mb-1">Subject</label>
                  <select id="arenaTaskSubj" class="form-select form-select-sm" v-model="taskDraft.subject_id">
                    <option :value="null">Auto / None</option>
                    <option v-for="s in subjects" :key="s.id" :value="s.id">{{ s.name }}</option>
                  </select>
                </div>
                <div class="col-6 col-sm-3">
                  <label for="arenaTaskEst" class="form-label ef-text-secondary mb-1">Minutes</label>
                  <input id="arenaTaskEst" type="number" min="1" max="600" class="form-control form-control-sm" v-model.number="taskDraft.est_minutes" placeholder="30" />
                </div>
                <div class="col-6 col-sm-4">
                  <label for="arenaTaskPrio" class="form-label ef-text-secondary mb-1">Priority</label>
                  <select id="arenaTaskPrio" class="form-select form-select-sm" v-model.number="taskDraft.priority">
                    <option :value="1">High</option>
                    <option :value="2">Med</option>
                    <option :value="3">Low</option>
                  </select>
                </div>
              </div>
            </ef-disclosure>
          </form>

          <!-- Day Complete Celebration -->
          <div v-if="!loadingToday && tasks.length > 0 && todaySummary.done >= todaySummary.total" class="alert alert-success d-flex align-items-center gap-2 py-2 mb-3" role="status">
            <i class="bi bi-stars fs-5" aria-hidden="true"></i>
            <span>All planned tasks done for {{ selectedDate }}! Great steady progress.</span>
          </div>

          <!-- Task List -->
          <div v-if="loadingToday" style="min-height: 200px;">
            <ef-skeleton height="88px" :lines="2" />
          </div>
          <ef-empty-state
            v-else-if="tasks.length === 0"
            kind="tasks"
            title="You have 0 tasks planned here"
            description="Add one focused study block above or tap an example below to prefill."
            :examples="['Revise Optics 30m', 'Solve 20 mock questions #Practice 45m', 'Error Notebook review 20m !high']"
            @example="prefillExampleTask"
          />
          <div v-else class="d-flex flex-column gap-2" id="arenaTaskList">
            <div
              v-for="(tk, idx) in visibleTasks"
              :key="tk.id"
              class="ef-arena-task-row d-flex flex-wrap justify-content-between align-items-center gap-2"
              :class="{ 'is-done': tk.status === 'done' }"
            >
              <div class="d-flex align-items-start gap-3 flex-grow-1" style="min-width: 210px;">
                <input
                  type="checkbox"
                  class="form-check-input mt-1"
                  style="width: 20px; height: 20px;"
                  :id="'taskChk-' + tk.id"
                  :checked="tk.status === 'done'"
                  :aria-label="'Mark ' + tk.title + ' done'"
                  @change="toggleTaskDone(tk)"
                />
                <div>
                  <label :for="'taskChk-' + tk.id" class="fw-semibold d-block mb-1" :class="{ 'text-decoration-line-through text-muted': tk.status === 'done' }">
                    {{ tk.title }}
                  </label>
                  <div class="d-flex flex-wrap align-items-center gap-2">
                    <ef-chip v-if="subjectById(tk.subject_id)" :label="subjectById(tk.subject_id).name" :color="subjectById(tk.subject_id).color" />
                    <span class="ef-chip" :class="priorityBadgeClass(tk.priority)">{{ priorityLabel(tk.priority) }}</span>
                    <span v-if="tk.est_minutes" class="ef-chip ef-tabular">Est {{ tk.est_minutes }}m</span>
                    <span v-if="tk.actual_minutes" class="ef-chip ef-tone-success ef-tabular">{{ tk.actual_minutes }}m logged</span>
                    <span v-if="tk.routine_id" class="ef-chip ef-tone-info">Routine</span>
                    <span v-if="tk.carry_over_count > 0" class="ef-chip ef-tone-warning">Carried x{{ tk.carry_over_count }}</span>
                  </div>
                </div>
              </div>

              <div class="d-flex align-items-center gap-1 position-relative">
                <button
                  type="button"
                  class="btn btn-outline-primary btn-sm ef-touch-target"
                  @click="startTimer(tk)"
                  :aria-label="'Start focus timer for ' + tk.title"
                  title="Start focus timer"
                >
                  <i class="bi bi-play-fill" aria-hidden="true"></i>
                </button>
                <button
                  type="button"
                  class="btn btn-outline-secondary btn-sm ef-touch-target"
                  :disabled="idx === 0"
                  @click="moveTask(idx, -1)"
                  :aria-label="'Move ' + tk.title + ' up'"
                  title="Move up"
                >
                  <i class="bi bi-arrow-up" aria-hidden="true"></i>
                </button>
                <button
                  type="button"
                  class="btn btn-outline-secondary btn-sm ef-touch-target"
                  :disabled="idx === tasks.length - 1"
                  @click="moveTask(idx, 1)"
                  :aria-label="'Move ' + tk.title + ' down'"
                  title="Move down"
                >
                  <i class="bi bi-arrow-down" aria-hidden="true"></i>
                </button>
                <button
                  type="button"
                  class="btn btn-outline-secondary btn-sm ef-touch-target ef-row-menu-btn"
                  :aria-label="'More actions for ' + tk.title"
                  :aria-expanded="openRowMenuId === tk.id ? 'true' : 'false'"
                  @click="openRowMenuId = (openRowMenuId === tk.id ? null : tk.id)"
                >
                  <i class="bi bi-three-dots" aria-hidden="true"></i>
                </button>
                <div v-if="openRowMenuId === tk.id" class="ef-menu-popover" role="menu">
                  <button type="button" role="menuitem" class="ef-menu-item" @click="openRowMenuId = null; logQuickMinutes(tk, 25)">
                    <i class="bi bi-clock-history me-2" aria-hidden="true"></i>Log +25m focus
                  </button>
                  <button type="button" role="menuitem" class="ef-menu-item text-danger" @click="openRowMenuId = null; deleteTask(tk)">
                    <i class="bi bi-trash me-2" aria-hidden="true"></i>Delete {{ tk.title }}
                  </button>
                </div>
              </div>
            </div>
            <div v-if="tasks.length > taskVisibleLimit" class="text-center pt-2">
              <button type="button" class="btn btn-outline-secondary btn-sm" @click="taskVisibleLimit += 40">
                Show more tasks ({{ tasks.length - taskVisibleLimit }} remaining)
              </button>
            </div>
          </div>
        </ef-section-card>
      </section>

      <!-- TAB 2: SUBJECTS & TOPICS -->
      <section v-else-if="activeTab === 'subjects'" class="ef-arena-section" aria-label="Subjects and Topics">
        <ef-section-card title="Subjects & Mastery" description="Track topic confidence and unresolved Error Notebook items by subject.">
          <template #header-actions>
            <button type="button" id="arenaImportTestsBtn" class="btn btn-outline-secondary btn-sm" @click="importFromTests" :disabled="importingSubjects">
              <i class="bi bi-download me-1" aria-hidden="true"></i>{{ importingSubjects ? 'Importing...' : 'Import from My Tests' }}
            </button>
            <button type="button" id="arenaOpenAddSubjBtn" class="btn btn-ef-primary btn-sm" @click="addSubjectSheetOpen = true">
              <i class="bi bi-plus-lg me-1" aria-hidden="true"></i>Add Subject
            </button>
          </template>

          <ef-empty-state
            v-if="subjects.length === 0"
            kind="goals"
            title="No subjects tracked yet"
            description="Auto-import subjects from your existing exams or add a new subject manually."
            primary-label="Import from My Tests"
            @primary="importFromTests"
          />

          <div v-else class="row g-3">
            <div class="col-12 col-lg-6" v-for="s in subjects" :key="s.id">
              <div class="ef-card h-100">
                <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3 pb-2 border-bottom">
                  <div class="d-flex align-items-center gap-2">
                    <span class="ef-chip-dot" :style="{ backgroundColor: s.color, width: '12px', height: '12px' }"></span>
                    <h3 class="ef-h3 mb-0">{{ s.name }}</h3>
                  </div>
                  <div class="d-flex flex-wrap align-items-center gap-2">
                    <span v-if="s.test_accuracy_pct !== null && s.test_accuracy_pct !== undefined" class="ef-chip ef-tone-info ef-tabular">
                      {{ s.test_accuracy_pct }}% test accuracy
                    </span>
                    <router-link v-if="s.unresolved_errors > 0" to="/errors" class="ef-chip ef-tone-danger text-decoration-none">
                      {{ s.unresolved_errors }} open errors
                    </router-link>
                    <button type="button" class="btn btn-outline-danger btn-sm py-0 px-2" @click="deleteSubject(s)" :aria-label="'Delete subject ' + s.name">
                      <i class="bi bi-trash" aria-hidden="true"></i>
                    </button>
                  </div>
                </div>

                <!-- Topics -->
                <div class="d-flex flex-column gap-2 mb-3">
                  <div v-if="!s.topics || s.topics.length === 0" class="ef-text-secondary">No topics added yet.</div>
                  <div v-for="tp in (s.topics || [])" :key="tp.id" class="p-2 rounded border d-flex flex-wrap justify-content-between align-items-center gap-2">
                    <div>
                      <span class="fw-semibold small">{{ tp.name }}</span>
                      <span class="ef-text-secondary ms-2 ef-tabular">{{ tp.confidence }}/5</span>
                    </div>
                    <div class="d-flex flex-wrap align-items-center gap-1">
                      <select :aria-label="'Status for ' + tp.name" class="form-select form-select-sm py-0" style="width: auto;" v-model="tp.status" @change="updateTopic(tp)">
                        <option value="not_started">Not Started</option>
                        <option value="in_progress">In Progress</option>
                        <option value="mastered">Mastered</option>
                        <option value="needs_review">Needs Review</option>
                      </select>
                      <select :aria-label="'Confidence for ' + tp.name" class="form-select form-select-sm py-0" style="width: auto;" v-model.number="tp.confidence" @change="updateTopic(tp)">
                        <option v-for="n in 5" :key="n" :value="n">{{ n }}★</option>
                      </select>
                      <button type="button" class="btn btn-outline-danger btn-sm py-0 px-2" @click="deleteTopic(s, tp)" :aria-label="'Delete topic ' + tp.name">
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
        </ef-section-card>
      </section>

      <!-- TAB 3: WEEK & 90-DAY HEATMAP -->
      <section v-else-if="activeTab === 'week'" class="ef-arena-section" aria-label="Week and Consistency Heatmap">
        <ef-section-card title="Your Week & 90-Day Consistency" description="Tap any day or heatmap square to open and adjust its plan.">
          <template #header-actions>
            <div class="btn-group btn-group-sm" role="group" aria-label="Week navigation">
              <button type="button" class="btn btn-outline-secondary" @click="shiftWeek(-7)">Prev Week</button>
              <button type="button" class="btn btn-outline-secondary fw-semibold" @click="loadWeek(null)">This Week</button>
              <button type="button" class="btn btn-outline-secondary" @click="shiftWeek(7)">Next Week</button>
            </div>
            <button type="button" id="arenaPlanTomorrowBtn" class="btn btn-ef-primary btn-sm" @click="jumpToTomorrow">
              <i class="bi bi-calendar-plus me-1" aria-hidden="true"></i>Plan Tomorrow
            </button>
          </template>

          <div class="row g-2 mb-4" id="arenaWeekStrip">
            <div class="col-12 col-sm-6 col-md-4 col-xl" v-for="d in weekDays" :key="d.date">
              <div class="ef-arena-day-card h-100" :class="{ 'is-today': d.date === weekToday }" @click="openDayInToday(d.date)">
                <div class="d-flex justify-content-between align-items-center mb-1">
                  <strong class="small">{{ formatWeekday(d.date) }}</strong>
                  <span class="badge bg-body-secondary text-body ef-tabular">{{ d.done }}/{{ d.total }}</span>
                </div>
                <div class="ef-text-secondary mb-2 ef-tabular">{{ d.date }} &middot; {{ d.focus_minutes }}m</div>
                <div class="d-flex flex-column gap-1">
                  <div v-for="tk in d.tasks.slice(0, 3)" :key="tk.id" class="small text-truncate">
                    <i class="bi me-1" :class="tk.status === 'done' ? 'bi-check-square-fill text-success' : 'bi-square text-muted'" aria-hidden="true"></i>{{ tk.title }}
                  </div>
                  <div v-if="d.tasks.length > 3" class="ef-text-secondary">+{{ d.tasks.length - 3 }} more</div>
                </div>
              </div>
            </div>
          </div>

          <div class="pt-3 border-top">
            <h3 class="ef-h3 mb-1">90-Day Study Heatmap</h3>
            <p class="ef-text-secondary mb-3">Click any square to open that date in Today's Plan.</p>
            <div class="ef-arena-heatmap" role="group" aria-label="90-day focus heatmap">
              <div class="ef-arena-hm-col" v-for="(col, ci) in heatmapCols" :key="ci">
                <button
                  v-for="cell in col"
                  :key="cell.date"
                  type="button"
                  class="ef-arena-hm-cell"
                  :class="heatmapLevelClass(cell)"
                  :title="cell.date + ': ' + cell.tasks_done + ' tasks, ' + cell.focus_minutes + ' minutes'"
                  :aria-label="cell.date + ': ' + cell.tasks_done + ' tasks, ' + cell.focus_minutes + ' minutes'"
                  @click="openDayInToday(cell.date)"
                ></button>
              </div>
            </div>
          </div>
        </ef-section-card>
      </section>

      <!-- TAB 4: MANIFEST -->
      <section v-else-if="activeTab === 'manifest'" class="ef-arena-section" aria-label="Manifestation">
        <arena-manifest-tab
          mode="manifest"
          :user-id="store.user ? store.user.id : null"
          :today-iso="todayIso"
          :selected-date="selectedDate"
          @affirmation-updated="loadToday(selectedDate)"
          @outbox-changed="refreshOutboxCount"
        />
      </section>

      <!-- TAB 5: NOTES -->
      <section v-else-if="activeTab === 'notes'" class="ef-arena-section" aria-label="Daily Quick Notes">
        <arena-manifest-tab
          mode="notes"
          :user-id="store.user ? store.user.id : null"
          :today-iso="todayIso"
          :selected-date="selectedDate"
          @affirmation-updated="loadToday(selectedDate)"
          @outbox-changed="refreshOutboxCount"
        />
      </section>

      <!-- TAB 6: PROGRESS (DEEP ANALYSIS & PROGRESS CARD) -->
      <section v-else-if="activeTab === 'progress'" class="ef-arena-section" aria-label="Progress and Deep Analysis">
        <arena-analysis-tab :user-id="store.user ? store.user.id : null" />
      </section>

      <!-- Date Picker Sheet -->
      <ef-sheet :open="dateSheetOpen" title="Choose Plan Date" subtitle="Switch between Today, Tomorrow, or any day on your calendar." @close="dateSheetOpen = false">
        <ef-date-pick :model-value="selectedDate" label="Planned day" input-id="arenaSheetDateInput" @update:modelValue="(d) => { selectedDate = d; loadToday(d); dateSheetOpen = false; }" />
        <div class="d-flex gap-2 mt-3">
          <button type="button" class="btn btn-outline-secondary btn-sm" @click="shiftDate(-1); dateSheetOpen = false">Prev Day</button>
          <button type="button" class="btn btn-outline-secondary btn-sm" @click="goToToday(); dateSheetOpen = false">Jump to Today</button>
          <button type="button" class="btn btn-outline-secondary btn-sm" @click="shiftDate(1); dateSheetOpen = false">Next Day</button>
        </div>
      </ef-sheet>

      <!-- Routines Sheet -->
      <ef-sheet :open="routinesSheetOpen" title="Recurring Study Routines" subtitle="Routines automatically appear in your Today plan when scheduled." @close="routinesSheetOpen = false">
        <form @submit.prevent="addRoutine" class="d-flex flex-column gap-2 mb-3">
          <div>
            <label for="arenaRoutineTitle" class="form-label small fw-semibold mb-1">Routine title</label>
            <input id="arenaRoutineTitle" type="text" class="form-control form-control-sm" v-model="routineDraft.title" placeholder="e.g. Daily 20-min Formula Revision" required />
          </div>
          <div class="row g-2">
            <div class="col-6">
              <label for="arenaRoutineRec" class="form-label small fw-semibold mb-1">Schedule</label>
              <select id="arenaRoutineRec" class="form-select form-select-sm" v-model="routineDraft.recurrence">
                <option value="daily">Daily</option>
                <option value="weekdays">Weekdays</option>
                <option value="weekends">Weekends</option>
              </select>
            </div>
            <div class="col-6">
              <label for="arenaRoutineEst" class="form-label small fw-semibold mb-1">Minutes</label>
              <input id="arenaRoutineEst" type="number" min="5" max="300" class="form-control form-control-sm" v-model.number="routineDraft.est_minutes" />
            </div>
          </div>
          <button type="submit" class="btn btn-ef-primary btn-sm">Add Routine</button>
        </form>
        <div v-if="routines.length === 0" class="ef-text-secondary">No recurring routines yet.</div>
        <div v-else class="d-flex flex-column gap-2">
          <div v-for="rt in routines" :key="rt.id" class="border rounded p-2 d-flex justify-content-between align-items-center">
            <div>
              <div class="fw-semibold small">{{ rt.title }}</div>
              <div class="ef-text-secondary">{{ rt.recurrence }} &middot; {{ rt.est_minutes }}m</div>
            </div>
            <button type="button" class="btn btn-outline-danger btn-sm py-0 px-2" @click="deleteRoutine(rt)" :aria-label="'Delete routine ' + rt.title">
              <i class="bi bi-trash" aria-hidden="true"></i>
            </button>
          </div>
        </div>
      </ef-sheet>

      <!-- Add Subject Sheet -->
      <ef-sheet :open="addSubjectSheetOpen" title="Add Subject" subtitle="Choose a clear color tag for your tasks and mastery tracking." @close="addSubjectSheetOpen = false">
        <form @submit.prevent="addSubject" class="d-flex flex-column gap-3">
          <div>
            <label for="newSubjName" class="form-label small fw-semibold mb-1">Subject name</label>
            <input id="newSubjName" type="text" class="form-control" v-model="subjectDraft.name" required maxlength="100" placeholder="e.g. Deep Learning" />
          </div>
          <div>
            <div class="form-label small fw-semibold mb-1">Subject colour</div>
            <div class="d-flex flex-wrap gap-2">
              <button
                v-for="col in subjectColors"
                :key="col"
                type="button"
                class="btn p-1 rounded-circle border"
                :class="subjectDraft.color === col ? 'border-primary border-2' : ''"
                style="width: 34px; height: 34px;"
                :aria-label="'Select color ' + col"
                @click="subjectDraft.color = col"
              >
                <span class="d-block w-100 h-100 rounded-circle" :style="{ backgroundColor: col }"></span>
              </button>
            </div>
          </div>
          <button type="submit" id="arenaAddSubjectBtn" class="btn btn-ef-primary">Add Subject</button>
        </form>
      </ef-sheet>
    </div>
  `,
  setup() {
    const { ref, reactive, computed, watch, onMounted, onUnmounted } = Vue;

    const tabs = [
      { id: "today", label: "Today", icon: "bi-check2-circle" },
      { id: "subjects", label: "Subjects", icon: "bi-diagram-3" },
      { id: "week", label: "Week", icon: "bi-calendar3" },
      { id: "manifest", label: "Manifest", icon: "bi-stars" },
      { id: "notes", label: "Notes", icon: "bi-journal-text" },
      { id: "progress", label: "Progress", icon: "bi-graph-up" },
    ];
    const subjectColors = ["#0072B2", "#009E73", "#B45309", "#7C3AED", "#BE185D", "#0369A1", "#4D7C0F", "#334155"];

    const activeTab = ref("today");
    const todayIso = ref(new Date().toISOString().slice(0, 10));
    const selectedDate = ref(todayIso.value);
    const loadingToday = ref(true);
    const helpOpen = ref(false);
    const dateSheetOpen = ref(false);
    const routinesSheetOpen = ref(false);
    const addSubjectSheetOpen = ref(false);
    const openRowMenuId = ref(null);
    const importingSubjects = ref(false);
    const outboxCount = ref(0);
    const coachStep = ref(0);

    const tasks = ref([]);
    const subjects = ref([]);
    const routines = ref([]);
    const affirmations = ref([]);
    const affIdx = ref(0);
    const activeTimer = ref(null);
    const carryOverCount = ref(0);
    const todaySummary = ref({ done: 0, total: 0, est_minutes: 0, focus_minutes: 0, streak: 0 });
    const taskDraft = reactive({ title: "", subject_id: null, est_minutes: null, priority: 2 });
    const routineDraft = reactive({ title: "", recurrence: "daily", est_minutes: 30 });
    const subjectDraft = reactive({ name: "", color: "#0072B2" });
    const topicDrafts = reactive({});

    const weekDays = ref([]);
    const weekStart = ref("");
    const weekToday = ref("");
    const heatmap = ref([]);
    const taskVisibleLimit = ref(40);
    const visibleTasks = computed(() => tasks.value.slice(0, taskVisibleLimit.value));
    let celebratedForDate = "";

    const greetingText = computed(() => {
      const hr = new Date().getHours();
      const base = hr < 12 ? "Good morning" : hr < 17 ? "Good afternoon" : "Good evening";
      const name = store.user?.username ? `, ${store.user.username}` : "";
      return `${base}${name}`;
    });

    const tasksLeftText = computed(() => {
      const left = Math.max(0, Number(todaySummary.value.total || 0) - Number(todaySummary.value.done || 0));
      if (Number(todaySummary.value.total || 0) === 0) return "Ready for a calm study block";
      if (left === 0) return "Every task completed today";
      return `You have ${left} task${left === 1 ? "" : "s"} left today`;
    });

    const progressPct = computed(() => {
      const tot = Number(todaySummary.value.total || 0);
      const dn = Number(todaySummary.value.done || 0);
      return tot > 0 ? Math.round((dn / tot) * 100) : 0;
    });

    const currentAffirmation = computed(() =>
      affirmations.value.length ? affirmations.value[affIdx.value % affirmations.value.length] : null
    );

    const heatmapCols = computed(() => {
      const cols = [];
      for (let i = 0; i < heatmap.value.length; i += 7) cols.push(heatmap.value.slice(i, i + 7));
      return cols;
    });

    watch(
      () => [todaySummary.value.done, todaySummary.value.total],
      ([done, total]) => {
        if (total > 0 && done >= total && celebratedForDate !== selectedDate.value) {
          celebratedForDate = selectedDate.value;
          const prefersReduced = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
          if (!prefersReduced && typeof EfVendor !== "undefined" && EfVendor.ensureConfetti) {
            EfVendor.ensureConfetti().then((confetti) => {
              if (typeof confetti === "function") {
                const host = document.getElementById("arenaRoot");
                if (typeof confetti.create === "function" && host) {
                  const cvs = document.createElement("canvas");
                  cvs.setAttribute("aria-hidden", "true");
                  cvs.style.cssText = "position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:100;";
                  host.appendChild(cvs);
                  const fire = confetti.create(cvs, { resize: true, useWorker: false });
                  Promise.resolve(fire({ particleCount: 45, spread: 60, origin: { y: 0.7 } })).finally(() => {
                    setTimeout(() => cvs.remove(), 300);
                  });
                } else {
                  confetti({ particleCount: 45, spread: 60, origin: { y: 0.7 } });
                }
              }
            }).catch(() => {});
          }
        }
      }
    );

    function dismissCoach() {
      coachStep.value = 0;
      try { localStorage.setItem("ef_coach_arena_v1", "1"); } catch (_) {}
    }

    function subjectById(sid) {
      return subjects.value.find((s) => s.id === sid) || null;
    }

    function priorityLabel(p) {
      return p === 1 ? "High" : p === 3 ? "Low" : "Med";
    }

    function priorityBadgeClass(p) {
      if (p === 1) return "ef-tone-danger";
      if (p === 3) return "";
      return "ef-tone-info";
    }

    async function refreshOutboxCount() {
      if (store.user?.id && typeof localDb !== "undefined" && localDb.getArenaOutbox) {
        try {
          const ops = await localDb.getArenaOutbox(store.user.id);
          outboxCount.value = ops.length;
        } catch (_) {}
      }
    }

    async function flushOutboxNow() {
      if (!store.user?.id || typeof localDb === "undefined" || !localDb.flushArenaOutbox) return;
      const res = await localDb.flushArenaOutbox(store.user.id);
      await refreshOutboxCount();
      if (res && res.flushed > 0) {
        store.toast(`Synced ${res.flushed} offline change(s).`, "success");
        await loadToday(selectedDate.value);
      }
    }

    function applyTodayPayload(res) {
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

    function prefillExampleTask(txt) {
      taskDraft.title = txt;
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
        if (tk.id > 0) await api.patch(`/api/arena/tasks/${tk.id}`, { status: nextStatus });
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
        addSubjectSheetOpen.value = false;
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
      openRowMenuId.value = null;
      if (id === "today") loadToday(selectedDate.value);
      if (id === "subjects") loadSubjects();
      if (id === "week") loadWeek(weekStart.value || null);
    }

    const onArenaSynced = async () => {
      await refreshOutboxCount();
      await loadToday(selectedDate.value);
    };

    onMounted(async () => {
      try {
        if (!localStorage.getItem("ef_coach_arena_v1")) coachStep.value = 1;
      } catch (_) {}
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
      subjectColors,
      activeTab,
      switchTab,
      todayIso,
      selectedDate,
      loadingToday,
      helpOpen,
      dateSheetOpen,
      routinesSheetOpen,
      addSubjectSheetOpen,
      openRowMenuId,
      coachStep,
      dismissCoach,
      greetingText,
      tasksLeftText,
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
      prefillExampleTask,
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
    };
  },
};
if (typeof window !== "undefined") window.ArenaView = ArenaView;
