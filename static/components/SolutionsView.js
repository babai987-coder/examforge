/* Section 3: Answers & Solutions Date Timeline (#/solutions) */

const SolutionsView = {
  template: `
    <div id="solutionsTimelineRoot">
      <ef-page-header
        title="Answers & Solutions"
        description="Browse your tests day by day, inspect score trends, and open full exam solutions."
        help-tip="Click any day or exam card to review answers and explanations. Use the mini calendar or date range to jump straight to a day."
      >
        <template #actions>
          <div class="d-flex flex-wrap align-items-center gap-2">
            <label for="solutionsTestSearch" class="visually-hidden">Search submitted tests</label>
            <input
              id="solutionsTestSearch"
              type="search"
              aria-label="Search submitted tests"
              class="form-control ef-touch-target"
              style="width: 195px;"
              placeholder="Search tests..."
              v-model="testSearch"
            />
            <select id="solutionsSortSelect" aria-label="Sort submitted tests by date" class="form-select ef-touch-target" style="width: auto;" v-model="attemptSort">
              <option value="newest">Newest first</option>
              <option value="oldest">Oldest first</option>
            </select>
          </div>
        </template>
      </ef-page-header>

      <!-- Filters + Month Mini Calendar -->
      <div class="ef-card mb-4">
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
          <div class="d-flex flex-wrap align-items-center gap-2">
            <ef-segmented
              :options="typeOptions"
              v-model="examType"
              aria-label="Filter tests by duration"
            />
            <div class="btn-group btn-group-sm" role="group" aria-label="Date range presets">
              <button type="button" class="btn" :class="rangePreset === 'all' ? 'btn-ef-primary' : 'btn-outline-secondary'" @click="applyRangePreset('all')">All dates</button>
              <button type="button" class="btn" :class="rangePreset === '7d' ? 'btn-ef-primary' : 'btn-outline-secondary'" @click="applyRangePreset('7d')">7d</button>
              <button type="button" class="btn" :class="rangePreset === '30d' ? 'btn-ef-primary' : 'btn-outline-secondary'" @click="applyRangePreset('30d')">30d</button>
              <button type="button" class="btn" :class="customRangeOpen ? 'btn-ef-primary' : 'btn-outline-secondary'" @click="customRangeOpen = !customRangeOpen">Range</button>
            </div>
            <button
              v-if="selectedCalDay || fromDate || toDate"
              type="button"
              class="ef-chip ef-tone-accent border-0"
              @click="clearDateFilters"
            >
              <span>{{ selectedCalDay ? ('Day: ' + selectedCalDay) : (fromDate + ' .. ' + (toDate || '...')) }}</span>
              <i class="bi bi-x-lg ms-1" aria-hidden="true"></i>
            </button>
          </div>
          <button
            type="button"
            class="btn btn-outline-secondary btn-sm"
            :aria-expanded="calExpanded ? 'true' : 'false'"
            @click="calExpanded = !calExpanded"
          >
            <i class="bi bi-calendar3 me-1" aria-hidden="true"></i>{{ calExpanded ? 'Hide calendar' : monthLabel }}
          </button>
        </div>

        <div v-if="customRangeOpen" class="row g-2 align-items-end mb-3 pb-2 border-bottom">
          <div class="col-6 col-sm-auto">
            <label for="solRangeFrom" class="form-label small text-muted mb-1">From</label>
            <input id="solRangeFrom" type="date" class="form-control form-control-sm" v-model="fromDate" @change="onCustomRangeChange" />
          </div>
          <div class="col-6 col-sm-auto">
            <label for="solRangeTo" class="form-label small text-muted mb-1">To</label>
            <input id="solRangeTo" type="date" class="form-control form-control-sm" v-model="toDate" @change="onCustomRangeChange" />
          </div>
        </div>

        <!-- Month Navigator & Mini Calendar -->
        <div v-if="calExpanded" data-testid="solutions-mini-calendar" class="ef-cal-mini">
          <div class="d-flex justify-content-between align-items-center mb-2">
            <div class="d-flex align-items-center gap-2">
              <button type="button" class="btn btn-outline-secondary btn-sm" aria-label="Previous month" @click="shiftMonth(-1)">
                <i class="bi bi-chevron-left" aria-hidden="true"></i>
              </button>
              <strong class="small">{{ monthLabel }}</strong>
              <button type="button" class="btn btn-outline-secondary btn-sm" aria-label="Next month" @click="shiftMonth(1)">
                <i class="bi bi-chevron-right" aria-hidden="true"></i>
              </button>
            </div>
            <div class="d-flex flex-wrap gap-2 small text-muted">
              <span class="d-inline-flex align-items-center gap-1"><span class="ef-cal-dot ef-cal-dot--att"></span>Attempt</span>
              <span class="d-inline-flex align-items-center gap-1"><span class="ef-cal-dot ef-cal-dot--err"></span>Mistakes</span>
              <span class="d-inline-flex align-items-center gap-1"><span class="ef-cal-dot ef-cal-dot--star"></span>Star</span>
              <span class="d-inline-flex align-items-center gap-1"><span class="ef-cal-dot ef-cal-dot--note"></span>Note</span>
            </div>
          </div>
          <div class="ef-cal-grid" role="region" :aria-label="'Activity calendar for ' + monthLabel">
            <div class="ef-cal-dow" v-for="dow in ['Mon','Tue','Wed','Thu','Fri','Sat','Sun']" :key="dow">{{ dow }}</div>
            <div v-for="blank in calendarLeadingBlanks" :key="'b-' + blank" class="ef-cal-empty" aria-hidden="true"></div>
            <button
              v-for="cell in calendarCells"
              :key="cell.date"
              type="button"
              class="ef-cal-day"
              :class="{ 'is-selected': selectedCalDay === cell.date, 'has-activity': cell.hasActivity }"
              :aria-label="cell.ariaLabel"
              @click="pickCalendarDay(cell.date)"
            >
              <span class="ef-cal-num">{{ cell.day }}</span>
              <span class="ef-cal-dots" aria-hidden="true">
                <span v-if="cell.has_attempts" class="ef-cal-dot ef-cal-dot--att"></span>
                <span v-if="cell.has_errors" class="ef-cal-dot ef-cal-dot--err"></span>
                <span v-if="cell.has_stars" class="ef-cal-dot ef-cal-dot--star"></span>
                <span v-if="cell.has_note" class="ef-cal-dot ef-cal-dot--note"></span>
              </span>
            </button>
          </div>
        </div>
      </div>

      <!-- Loading Skeleton -->
      <div v-if="loading && days.length === 0" class="d-flex flex-column gap-3 mb-4">
        <div class="ef-card" v-for="n in 2" :key="'sk-' + n">
          <ef-skeleton height="24px" width="35%" class="mb-3" />
          <div class="ef-err-test-grid">
            <ef-skeleton height="140px" />
            <ef-skeleton height="140px" />
          </div>
        </div>
      </div>

      <!-- Empty State -->
      <div v-else-if="displayDays.length === 0" class="ef-card">
        <ef-empty-state
          kind="exams"
          :title="hasActiveFilters ? 'No tests on this day yet' : 'No submitted attempts yet'"
          :description="hasActiveFilters ? 'No exams match this day or filter. Reset filters or jump to this day summary.' : 'Complete a mock test first, then return here to upload answer keys and review solutions.'"
          :primary-label="hasActiveFilters ? 'Show all dates' : 'Take a Test'"
          @primary="hasActiveFilters ? clearDateFilters() : $router.push('/take-test')"
        />
        <div v-if="selectedCalDay" class="text-center mt-2">
          <router-link :to="'/day/' + selectedCalDay" class="btn btn-outline-primary btn-sm">Open {{ selectedCalDay }} Day summary</router-link>
        </div>
      </div>

      <!-- Date Groups & Exam Cards -->
      <section v-else id="solutionsTestCardsGrid" class="ef-err-tests-section" aria-label="Submitted tests date-wise">
        <div
          v-for="day in displayDays"
          :key="day.date"
          :data-date="day.date"
          class="ef-day-group mb-4"
        >
          <div class="ef-day-group-hdr">
            <div>
              <div class="d-flex flex-wrap align-items-center gap-2">
                <h2 class="h5 mb-0">{{ day.heading }}</h2>
                <span class="ef-chip ef-tone-neutral">{{ day.takeaway_count || 0 }} takeaway{{ (day.takeaway_count || 0) === 1 ? '' : 's' }}</span>
              </div>
              <div class="d-flex flex-wrap gap-1 mt-2">
                <span class="ef-chip ef-tone-success ef-tabular">{{ day.counts?.correct || 0 }} Correct</span>
                <span class="ef-chip ef-tone-danger ef-tabular">{{ day.counts?.wrong || 0 }} Wrong</span>
                <span class="ef-chip ef-tone-neutral ef-tabular">{{ day.counts?.skipped || 0 }} Skipped</span>
                <span v-if="(day.counts?.starred || 0) > 0" class="ef-chip ef-tone-warning ef-tabular">{{ day.counts.starred }} Starred</span>
                <span v-if="(day.counts?.unscored || 0) > 0" class="ef-chip ef-tone-info ef-tabular">{{ day.counts.unscored }} Unscored</span>
              </div>
            </div>
            <div class="d-flex flex-wrap align-items-center gap-2">
              <router-link
                :to="'/day/' + day.date + '?tab=notes'"
                class="btn btn-outline-secondary btn-sm ef-touch-target d-inline-flex align-items-center gap-1"
                :title="day.has_note ? ('Day note: ' + day.note_preview) : 'Add day note'"
              >
                <i class="bi" :class="day.has_note ? 'bi-journal-check text-primary' : 'bi-journal-plus'" aria-hidden="true"></i>
                <span class="d-none d-sm-inline">{{ day.has_note ? 'Note saved' : 'Note' }}</span>
                <span class="visually-hidden">{{ day.has_note ? 'Note saved for ' : 'Add note for ' }}{{ day.date }}</span>
              </router-link>
              <router-link :to="'/day/' + day.date" class="btn btn-outline-primary btn-sm ef-touch-target d-inline-flex align-items-center">
                Day summary
              </router-link>
            </div>
          </div>

          <div v-if="(day.exam_cards || []).length === 0" class="border rounded p-3 small text-muted bg-body-tertiary">
            No tests submitted on this day (starred questions from earlier exams live in
            <router-link :to="'/day/' + day.date" class="fw-semibold text-decoration-none">Day summary</router-link>).
          </div>

          <div v-else class="ef-err-test-grid">
            <article
              v-for="card in day.exam_cards"
              :key="'sol-card-' + card.attempt_id"
              class="ef-err-test-card"
            >
              <div class="ef-err-test-card-head">
                <div class="d-flex flex-wrap align-items-center gap-1">
                  <span class="ef-err-date-pill" v-if="card.time">
                    <i class="bi bi-clock" aria-hidden="true"></i>
                    {{ card.time }}
                  </span>
                  <span class="ef-chip ef-tone-neutral">{{ card.duration_min ? card.duration_min + 'm' : card.type }}</span>
                  <span v-if="card.is_retry" class="ef-chip ef-tone-info">Retry</span>
                  <span v-if="card.in_progress" class="ef-chip ef-tone-warning">In progress</span>
                </div>
                <button
                  v-if="card.exam_id"
                  type="button"
                  class="ef-err-card-del-btn"
                  :aria-label="'Delete test ' + card.title"
                  :title="'Delete ' + card.title + ' everywhere'"
                  @click.stop="removeExamById(card.exam_id, card.title)"
                >
                  <i class="bi bi-trash3" aria-hidden="true"></i>
                  <span class="d-none d-sm-inline">Delete</span>
                </button>
              </div>
              <div
                role="button"
                tabindex="0"
                class="ef-err-test-card-btn"
                @click="openSolutions(card)"
                @keydown.enter.prevent="openSolutions(card)"
                @keydown.space.prevent="openSolutions(card)"
              >
                <div class="d-flex align-items-center gap-3 w-100 mb-2">
                  <ef-progress-ring
                    :percent="card.percent ?? 0"
                    :size="46"
                    :stroke="5"
                    :label="card.percent != null ? (Math.round(card.percent) + '%') : '—'"
                  />
                  <div class="flex-grow-1 min-w-0">
                    <div class="ef-err-test-card-title mb-1 text-truncate">{{ card.title }}</div>
                    <div class="small text-muted ef-tabular">
                      {{ card.has_key ? (card.score + ' / ' + card.max_score) : 'Unscored' }}
                      · {{ formatCardTime(card.time_spent_sec) }}
                    </div>
                  </div>
                </div>
                <div class="d-flex flex-wrap gap-1 mb-2">
                  <span class="ef-chip ef-tone-success ef-tabular">{{ card.correct || 0 }} Correct</span>
                  <span class="ef-chip ef-tone-danger ef-tabular">{{ card.wrong || 0 }} Wrong</span>
                  <span class="ef-chip ef-tone-neutral ef-tabular">{{ card.skipped || 0 }} Skipped</span>
                  <span v-if="(card.starred || 0) > 0" class="ef-chip ef-tone-warning ef-tabular">&#9733; {{ card.starred }}</span>
                  <span v-if="card.key_status === 'from PDF, unverified'" class="ef-chip ef-tone-info">Keys: from PDF, unverified</span>
                  <span v-else-if="card.key_status === 'verified'" class="ef-chip ef-tone-neutral">Keys: verified</span>
                  <span v-else class="ef-chip ef-tone-warning">No key</span>
                </div>
              </div>
              <div class="ef-sol-card-actions">
                <button type="button" class="btn btn-ef-primary btn-sm flex-grow-1" @click.stop="openSolutions(card)">
                  {{ card.in_progress ? 'Resume test' : 'Open solutions' }}
                </button>
                <button type="button" class="btn btn-outline-secondary btn-sm flex-grow-1" @click.stop="openMistakes(card)">
                  Open mistakes
                </button>
              </div>
            </article>
          </div>
        </div>

        <div v-if="hasMore" class="text-center mt-3 mb-4">
          <button type="button" class="btn btn-outline-secondary" :disabled="loadingMore" @click="loadMore">
            {{ loadingMore ? 'Loading...' : 'Load earlier month' }}
          </button>
        </div>
      </section>
    </div>
  `,

  setup() {
    const { ref, computed, onMounted, watch } = Vue;
    const router = VueRouter.useRouter();

    const loading = ref(true);
    const loadingMore = ref(false);
    const days = ref([]);
    const hasMore = ref(false);
    const nextCursor = ref(null);
    const testSearch = ref("");
    const attemptSort = ref("newest");
    const examType = ref("all");
    const rangePreset = ref("all");
    const customRangeOpen = ref(false);
    const fromDate = ref("");
    const toDate = ref("");
    const selectedCalDay = ref("");
    const calExpanded = ref(true);
    const activeMonth = ref(new Date().toISOString().slice(0, 7));
    const calDaysMap = ref({});
    let _calAutoInitialized = false;
    let _searchTimer = null;

    const typeOptions = [
      { id: "all", label: "All" },
      { id: "1h", label: "1h" },
      { id: "2h", label: "2h" },
      { id: "3h", label: "3h" },
    ];

    const hasActiveFilters = computed(() => {
      return Boolean(
        selectedCalDay.value
        || fromDate.value
        || toDate.value
        || testSearch.value.trim()
        || examType.value !== "all"
      );
    });

    const displayDays = computed(() => {
      const list = [...days.value];
      if (attemptSort.value === "oldest") {
        return list.reverse().map((d) => ({
          ...d,
          exam_cards: [...(d.exam_cards || [])].reverse(),
        }));
      }
      return list;
    });

    const monthLabel = computed(() => {
      const [y, m] = String(activeMonth.value || "2026-01").split("-").map(Number);
      try {
        return new Intl.DateTimeFormat("en-US", { month: "long", year: "numeric" }).format(new Date(Date.UTC(y, (m || 1) - 1, 1)));
      } catch (_) {
        return activeMonth.value;
      }
    });

    const calendarLeadingBlanks = computed(() => {
      const [y, m] = String(activeMonth.value || "2026-01").split("-").map(Number);
      const jsDow = new Date(Date.UTC(y, (m || 1) - 1, 1)).getUTCDay(); // 0=Sun..6=Sat
      return (jsDow + 6) % 7; // Mon=0..Sun=6
    });

    const calendarCells = computed(() => {
      const [y, m] = String(activeMonth.value || "2026-01").split("-").map(Number);
      const total = new Date(Date.UTC(y, m, 0)).getUTCDate();
      const cells = [];
      for (let d = 1; d <= total; d++) {
        const ymd = `${y}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
        const info = calDaysMap.value[ymd] || {};
        const parts = [];
        if (info.has_attempts) parts.push("tests");
        if (info.has_errors) parts.push("mistakes");
        if (info.has_stars) parts.push("stars");
        if (info.has_note) parts.push("note");
        cells.push({
          day: d,
          date: ymd,
          has_attempts: Boolean(info.has_attempts),
          has_errors: Boolean(info.has_errors),
          has_stars: Boolean(info.has_stars),
          has_note: Boolean(info.has_note),
          hasActivity: parts.length > 0,
          ariaLabel: parts.length ? `${d} ${monthLabel.value} (${ymd}): ${parts.join(", ")}` : `${d} ${monthLabel.value} (${ymd}): no activity`,
        });
      }
      return cells;
    });

    function formatCardTime(sec) {
      const s = Math.max(0, Number(sec || 0));
      const m = Math.floor(s / 60);
      return m > 0 ? `${m}m` : `${s}s`;
    }

    function buildDaysQuery(cursorArg) {
      const params = new URLSearchParams();
      params.set("section", "solutions");
      if (examType.value && examType.value !== "all") params.set("type", examType.value);
      if (testSearch.value.trim()) params.set("q", testSearch.value.trim());
      if (fromDate.value) params.set("from", fromDate.value);
      if (toDate.value) params.set("to", toDate.value);
      if (cursorArg) params.set("cursor", cursorArg);
      return `/api/review/days?${params.toString()}`;
    }

    async function loadCalendar() {
      try {
        const res = await api.get(`/api/review/calendar?month=${encodeURIComponent(activeMonth.value)}`);
        calDaysMap.value = res.days || {};
      } catch (_) {
        calDaysMap.value = {};
      }
    }

    async function loadDays(reset = true) {
      if (reset) loading.value = true;
      else loadingMore.value = true;
      try {
        const url = buildDaysQuery(reset ? null : nextCursor.value);
        const res = await api.get(url);
        if (reset) {
          days.value = res.days || [];
          if (!_calAutoInitialized && days.value.length > 0) {
            _calAutoInitialized = true;
            const firstMonth = String(days.value[0].date || "").slice(0, 7);
            if (firstMonth && firstMonth !== activeMonth.value) {
              activeMonth.value = firstMonth;
              loadCalendar();
            }
          }
        } else {
          days.value = [...days.value, ...(res.days || [])];
        }
        hasMore.value = Boolean(res.has_more);
        nextCursor.value = res.next_cursor || null;
      } catch (err) {
        if (reset) days.value = [];
        store.toast(err.message || "Failed to load solutions timeline.", "error");
      } finally {
        loading.value = false;
        loadingMore.value = false;
      }
    }

    async function loadMore() {
      if (!hasMore.value || !nextCursor.value || loadingMore.value) return;
      await loadDays(false);
    }

    function shiftMonth(delta) {
      const [y, m] = String(activeMonth.value || "2026-01").split("-").map(Number);
      const d = new Date(Date.UTC(y, (m || 1) - 1 + delta, 1));
      activeMonth.value = `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, "0")}`;
      loadCalendar();
    }

    function pickCalendarDay(ymd) {
      if (selectedCalDay.value === ymd) {
        clearDateFilters();
        return;
      }
      selectedCalDay.value = ymd;
      fromDate.value = ymd;
      toDate.value = ymd;
      rangePreset.value = "custom";
      loadDays(true);
    }

    function applyRangePreset(preset) {
      rangePreset.value = preset;
      selectedCalDay.value = "";
      if (preset === "all") {
        fromDate.value = "";
        toDate.value = "";
      } else {
        const now = new Date();
        const span = preset === "7d" ? 6 : 29;
        const start = new Date(now.getTime() - span * 86400000);
        fromDate.value = start.toISOString().slice(0, 10);
        toDate.value = now.toISOString().slice(0, 10);
      }
      loadDays(true);
    }

    function onCustomRangeChange() {
      selectedCalDay.value = "";
      rangePreset.value = "custom";
      loadDays(true);
    }

    function clearDateFilters() {
      selectedCalDay.value = "";
      fromDate.value = "";
      toDate.value = "";
      rangePreset.value = "all";
      examType.value = "all";
      testSearch.value = "";
      loadDays(true);
    }

    function openSolutions(card) {
      if (!card || !card.attempt_id) return;
      if (card.in_progress) router.push(`/exam/${card.attempt_id}`);
      else router.push(`/solutions/${card.attempt_id}`);
    }

    function openMistakes(card) {
      if (!card || !card.attempt_id) return;
      router.push(`/errors/${card.attempt_id}`);
    }

    async function removeExamById(exId, exTitle = "test") {
      if (!exId) return;
      try {
        await api.del(`/api/exams/${exId}`);
        if (store.user?.id && typeof localDb !== "undefined" && localDb.clearSwrCache) {
          await localDb.clearSwrCache(store.user.id);
        }
        store.toast(`Removed "${exTitle}" everywhere.`, "info", async () => {
          await api.post(`/api/exams/${exId}/restore`, {});
          if (store.user?.id && typeof localDb !== "undefined" && localDb.clearSwrCache) {
            await localDb.clearSwrCache(store.user.id);
          }
          await Promise.all([loadDays(true), loadCalendar()]);
        });
        await Promise.all([loadDays(true), loadCalendar()]);
      } catch (err) {
        store.toast(err.message || "Could not remove test.", "error");
      }
    }

    watch(examType, () => loadDays(true));
    watch(testSearch, () => {
      clearTimeout(_searchTimer);
      _searchTimer = setTimeout(() => loadDays(true), 220);
    });

    onMounted(() => {
      loadCalendar();
      loadDays(true);
    });

    return {
      loading,
      loadingMore,
      days,
      displayDays,
      hasMore,
      testSearch,
      attemptSort,
      examType,
      typeOptions,
      rangePreset,
      customRangeOpen,
      fromDate,
      toDate,
      selectedCalDay,
      hasActiveFilters,
      calExpanded,
      activeMonth,
      monthLabel,
      calendarLeadingBlanks,
      calendarCells,
      formatCardTime,
      loadMore,
      shiftMonth,
      pickCalendarDay,
      applyRangePreset,
      onCustomRangeChange,
      clearDateFilters,
      openSolutions,
      openMistakes,
      removeExamById,
    };
  },
};
if (typeof window !== "undefined") window.SolutionsView = SolutionsView;
