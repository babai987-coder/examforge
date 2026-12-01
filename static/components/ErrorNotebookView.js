/* Section 4: Error Analysis (Mistake Notebook) */

const ErrorNotebookView = {
  template: `
    <div>
      <div class="d-flex flex-wrap justify-content-between align-items-center gap-3 mb-4 no-print">
        <div>
          <h2 class="mb-1">Error Analysis Notebook</h2>
          <p class="text-muted mb-0">Wrong and skipped questions are captured automatically for spaced-repetition mastery.</p>
        </div>
        <div class="d-flex gap-2">
          <button class="btn btn-outline-secondary btn-sm" @click="exportPrintPdf" :disabled="errors.length === 0">
            <i class="bi bi-printer me-1"></i>Export Printable PDF
          </button>
          <button class="btn btn-ef-primary btn-sm" @click="startRetryQuiz" :disabled="unresolvedCount === 0">
            <i class="bi bi-arrow-repeat me-1"></i>Retry Mode ({{ unresolvedCount }})
          </button>
        </div>
      </div>

      <!-- Exam Type Tabs -->
      <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3 no-print">
        <div class="btn-group" role="group">
          <button
            v-for="t in [{k:'all', l:'All Errors'}, {k:'1h', l:'1 Hour Errors'}, {k:'2h', l:'2 Hour Errors'}, {k:'3h', l:'3 Hour Errors'}]"
            :key="t.k"
            class="btn btn-sm"
            :class="activeType === t.k ? 'btn-ef-primary' : 'btn-outline-secondary'"
            @click="activeType = t.k; loadErrors()"
          >{{ t.l }}</button>
        </div>
        <div class="form-check form-switch">
          <input class="form-check-input" type="checkbox" id="dueTodaySwitch" v-model="dueTodayOnly" @change="loadErrors" />
          <label class="form-check-label small fw-semibold" for="dueTodaySwitch">Revise Today (Spaced Repetition)</label>
        </div>
      </div>

      <!-- Search & Filters -->
      <div class="ef-card mb-4 no-print">
        <div class="row g-2">
          <div class="col-md-4">
            <input type="search" class="form-control form-control-sm" placeholder="Search question or note..." v-model="searchText" @input="loadErrors" />
          </div>
          <div class="col-6 col-md-3">
            <select class="form-select form-select-sm" v-model="filterSubject" @change="loadErrors">
              <option value="">All Subjects</option>
              <option v-for="s in availableSubjects" :key="s" :value="s">{{ s }}</option>
            </select>
          </div>
          <div class="col-6 col-md-3">
            <select class="form-select form-select-sm" v-model="filterTag" @change="loadErrors">
              <option value="">All Reason Tags</option>
              <option v-for="tag in reasonTags" :key="tag" :value="tag">{{ tag }}</option>
            </select>
          </div>
          <div class="col-12 col-md-2">
            <select class="form-select form-select-sm" v-model="filterStatus" @change="loadErrors">
              <option value="">All Status</option>
              <option value="Unresolved">Unresolved</option>
              <option value="Revised">Revised</option>
              <option value="Mastered">Mastered</option>
            </select>
          </div>
        </div>
      </div>

      <!-- Empty State -->
      <div v-if="!loading && errors.length === 0" class="ef-card text-center py-5">
        <i class="bi bi-journal-check fs-1 text-success d-block mb-2"></i>
        <h5>No Errors Found</h5>
        <p class="text-muted mb-0">Great work! Either you haven't missed any questions in this filter, or you've cleared your queue.</p>
      </div>

      <!-- Grouped Error Cards (Windowed / Virtualized) -->
      <div v-else ref="errListRef" class="d-flex flex-column gap-3">
        <div
          v-for="err in visibleErrors"
          :key="err.id"
          class="ef-card"
          :class="{ 'ef-error-mastered': err.status === 'Mastered' }"
        >
          <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2 pb-2 border-bottom">
            <div class="d-flex flex-wrap align-items-center gap-2">
              <span class="badge ef-badge-accent">{{ err.exam_type }}</span>
              <span class="fw-semibold small">{{ err.exam_title }}</span>
              <span class="badge bg-secondary-subtle text-body">{{ err.question?.subject }} · {{ err.question?.topic }}</span>
            </div>
            <div class="d-flex align-items-center gap-2 no-print">
              <select class="form-select form-select-sm" style="width: auto;" v-model="err.reason_tag" @change="updateEntry(err)">
                <option value="">Reason Tag...</option>
                <option v-for="tag in reasonTags" :key="tag" :value="tag">{{ tag }}</option>
              </select>
              <select class="form-select form-select-sm" style="width: auto;" v-model="err.status" @change="updateEntry(err)">
                <option value="Unresolved">Unresolved</option>
                <option value="Revised">Revised</option>
                <option value="Mastered">Mastered</option>
              </select>
            </div>
          </div>

          <div class="fw-medium mb-2" style="white-space: pre-line;">
            <strong>Q{{ err.question?.number }}.</strong> {{ err.question?.text }}
          </div>

          <div class="d-flex flex-wrap gap-3 small mb-2">
            <span>
              Your Answer:
              <strong class="text-danger">{{ err.chosen_option || 'Skipped' }}</strong>
            </span>
            <span>
              Correct Answer:
              <strong class="text-success">{{ err.question?.correct_option || '—' }}</strong>
            </span>
            <span class="text-muted">Retries: {{ err.times_retried }}</span>
          </div>

          <div v-if="err.question?.explanation" class="p-2 rounded bg-body-tertiary border small mb-2">
            <strong>Explanation:</strong> {{ err.question.explanation }}
          </div>

          <div class="input-group input-group-sm no-print">
            <span class="input-group-text"><i class="bi bi-sticky"></i></span>
            <input
              type="text"
              class="form-control"
              placeholder="Write takeaway / mistake note..."
              v-model="err.note"
              @change="updateEntry(err)"
            />
          </div>
          <div v-if="err.note" class="d-none d-print-block small mt-1">
            <strong>Note:</strong> {{ err.note }}
          </div>
        </div>
        <div v-if="visibleCount < errors.length" class="text-center py-2 no-print">
          <button class="btn btn-outline-secondary btn-sm" @click="visibleCount += 25">
            Show More ({{ errors.length - visibleCount }} remaining)
          </button>
        </div>
      </div>
    </div>
  `,

  setup() {
    const { ref, computed, onMounted, nextTick } = Vue;
    const router = VueRouter.useRouter();

    const activeType = ref("all");
    const dueTodayOnly = ref(false);
    const searchText = ref("");
    const filterSubject = ref("");
    const filterTag = ref("");
    const filterStatus = ref("");
    const loading = ref(true);
    const errors = ref([]);
    const visibleCount = ref(25);
    const errListRef = ref(null);

    const visibleErrors = computed(() => errors.value.slice(0, visibleCount.value));

    const reasonTags = ["Concept gap", "Silly mistake", "Calculation error", "Time pressure", "Guess"];

    const availableSubjects = computed(() => {
      const set = new Set(errors.value.map((e) => e.question?.subject).filter(Boolean));
      return Array.from(set).sort();
    });

    const unresolvedCount = computed(() => errors.value.filter((e) => e.status !== "Mastered").length);

    async function loadErrors() {
      loading.value = true;
      try {
        const params = new URLSearchParams({ type: activeType.value });
        if (filterSubject.value) params.set("subject", filterSubject.value);
        if (filterTag.value) params.set("tag", filterTag.value);
        if (filterStatus.value) params.set("status", filterStatus.value);
        if (searchText.value.trim()) params.set("q", searchText.value.trim());
        if (dueTodayOnly.value) params.set("due_today", "1");

        const res = await api.get(`/api/errors?${params.toString()}`);
        errors.value = res.errors || [];
        loading.value = false;
        await nextTick();
        renderMathIn(errListRef.value);
      } catch (err) {
        store.toast(err.message, "error");
        loading.value = false;
      }
    }

    async function updateEntry(err) {
      try {
        await api.patch(`/api/errors/${err.id}`, {
          reason_tag: err.reason_tag,
          status: err.status,
          note: err.note,
        });
        store.toast("Error entry updated.", "success");
      } catch (e) {
        store.toast(e.message, "error");
      }
    }

    async function startRetryQuiz() {
      const ids = errors.value.filter((e) => e.status !== "Mastered").map((e) => e.id);
      if (ids.length === 0) return;
      try {
        const res = await api.post("/api/errors/retry", { error_ids: ids });
        router.push(`/exam/${res.attempt_id}`);
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    function exportPrintPdf() {
      window.print();
    }

    onMounted(loadErrors);

    return {
      activeType,
      dueTodayOnly,
      searchText,
      filterSubject,
      filterTag,
      filterStatus,
      loading,
      errors,
      visibleCount,
      visibleErrors,
      errListRef,
      reasonTags,
      availableSubjects,
      unresolvedCount,
      loadErrors,
      updateEntry,
      startRetryQuiz,
      exportPrintPdf,
    };
  },
};

