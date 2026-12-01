/* Section 3: Answers & Solutions */

const SolutionsView = {
  template: `
    <div>
      <div class="d-flex flex-wrap justify-content-between align-items-center gap-3 mb-4">
        <div>
          <h2 class="mb-1">Answers &amp; Solutions</h2>
          <p class="text-muted mb-0">Upload an answer key or solutions PDF, review your responses, and add study notes.</p>
        </div>
        <select class="form-select form-select-sm" style="max-width: 340px;" v-model="selectedAttemptId" @change="loadAttempt">
          <option v-for="att in attempts" :key="att.id" :value="att.id">
            {{ att.is_retry ? '[Retry] ' : '' }}{{ att.exam_title }} · {{ att.has_answer_key ? (att.score + '/' + att.max_score) : 'Unscored' }} ({{ att.exam_type }})
          </option>
        </select>
      </div>

      <div v-if="attempts.length === 0" class="ef-card text-center py-5">
        <i class="bi bi-check2-square fs-1 text-muted d-block mb-2"></i>
        <h5>No Submitted Attempts Yet</h5>
        <p class="text-muted mb-3">Complete a mock test first, then return here to upload answer keys and review solutions.</p>
        <router-link to="/take-test" class="btn btn-ef-primary">Take a Test</router-link>
      </div>

      <template v-else-if="detail">
        <!-- Answer Key & Solutions Action Bar -->
        <div class="ef-card mb-4">
          <div class="d-flex flex-wrap justify-content-between align-items-center gap-3">
            <div>
              <h5 class="mb-1">
                {{ detail.exam.title }}
                <span v-if="detail.attempt.is_retry" class="badge bg-info text-dark ms-2">Retry</span>
              </h5>
              <div class="small text-muted" v-if="detail.attempt.has_answer_key">
                Score: <strong class="text-body">{{ detail.attempt.score }} / {{ detail.attempt.max_score }}</strong> ·
                <span class="text-success">{{ detail.attempt.correct_count }} Correct</span> ·
                <span class="text-danger">{{ detail.attempt.wrong_count }} Wrong</span> ·
                <span>{{ detail.attempt.skipped_count }} Skipped</span>
              </div>
              <div class="small text-warning fw-semibold" v-else>
                <i class="bi bi-info-circle me-1"></i>Not scored yet, upload answer key ({{ detail.attempt.attempted_count }}/{{ detail.attempt.total_questions }} attempted)
              </div>
            </div>
            <div class="d-flex flex-wrap gap-2">
              <label class="btn btn-outline-primary btn-sm mb-0">
                <i class="bi bi-key me-1"></i>Upload Answer Key PDF
                <input type="file" accept=".pdf" class="d-none" @change="uploadAnswerKeyPdf" />
              </label>
              <button class="btn btn-outline-secondary btn-sm" @click="openManualKeyModal">
                <i class="bi bi-grid-3x3-gap me-1"></i>Manual Key Grid
              </button>
              <label class="btn btn-ef-primary btn-sm mb-0">
                <i class="bi bi-file-earmark-text me-1"></i>Upload Solutions PDF
                <input type="file" accept=".pdf" class="d-none" @change="uploadSolutionsPdf" />
              </label>
            </div>
          </div>
        </div>

        <!-- Filters -->
        <div class="d-flex flex-wrap gap-2 mb-3">
          <button
            v-for="f in ['All', 'Wrong', 'Skipped', 'Correct', 'Marked']"
            :key="f"
            class="btn btn-sm"
            :class="filter === f ? 'btn-ef-primary' : 'btn-outline-secondary'"
            @click="filter = f"
          >{{ f }}</button>
        </div>

        <!-- Question Cards -->
        <div ref="listRef" class="d-flex flex-column gap-3">
          <div v-for="q in filteredQuestions" :key="q.id" class="ef-card">
            <div class="d-flex justify-content-between align-items-center mb-2">
              <div class="d-flex align-items-center gap-2">
                <span class="badge ef-badge-accent">Q{{ q.number }}</span>
                <span class="badge" :class="statusChipClass(q)">{{ statusLabel(q) }}</span>
                <span class="small text-muted"><i class="bi bi-clock me-1"></i>{{ q.response?.time_spent_sec || 0 }}s</span>
              </div>
              <button class="btn btn-sm btn-link p-0 text-decoration-none" @click="toggleStar(q)" title="Star question">
                <i class="bi fs-5" :class="q.starred ? 'bi-star-fill text-warning' : 'bi-star text-muted'"></i>
              </button>
            </div>

            <div class="mb-3 fw-medium" style="white-space: pre-line;">{{ q.text }}</div>
            <div v-if="q.image_path" class="mb-3">
              <img :src="'/uploads/' + q.image_path" class="img-fluid rounded border" style="max-height: 220px;" alt="Question diagram" />
            </div>

            <div class="row g-2 mb-3">
              <div class="col-md-6" v-for="opt in ['A', 'B', 'C', 'D']" :key="opt">
                <div class="p-2 rounded border small d-flex align-items-center gap-2" :class="optionHighlight(q, opt)">
                  <strong>{{ opt }})</strong>
                  <span>{{ q.options[opt] }}</span>
                </div>
              </div>
            </div>

            <div v-if="q.explanation" class="p-3 rounded bg-body-tertiary border small mb-2">
              <div class="fw-semibold mb-1"><i class="bi bi-lightbulb me-1 text-warning"></i>Explanation</div>
              <div>{{ q.explanation }}</div>
            </div>
            <div v-else-if="q.page_image_path" class="mb-2">
              <small class="text-muted d-block mb-1">Solution page fallback:</small>
              <img :src="'/uploads/' + q.page_image_path" class="img-fluid rounded border" style="max-height: 240px;" alt="Page fallback" />
            </div>

            <!-- Personal Note -->
            <div class="input-group input-group-sm mt-2">
              <span class="input-group-text"><i class="bi bi-pencil"></i></span>
              <input
                type="text"
                class="form-control"
                placeholder="Add your personal study note..."
                v-model="q.note"
                @change="saveNote(q)"
              />
            </div>
          </div>
        </div>
      </template>

      <!-- Manual Answer Key Grid Modal -->
      <div class="ef-modal-backdrop" v-if="manualKeyOpen" @click.self="manualKeyOpen = false">
        <div class="ef-modal-card shadow-lg" style="max-width: 640px;">
          <div class="d-flex justify-content-between align-items-center mb-3">
            <h5 class="mb-0">Manual Answer Key Grid</h5>
            <button class="btn-close" @click="manualKeyOpen = false"></button>
          </div>
          <div class="row g-2 mb-3" style="max-height: 400px; overflow-y: auto;">
            <div class="col-6 col-sm-4" v-for="q in detail.questions" :key="q.id">
              <div class="border rounded p-2 d-flex justify-content-between align-items-center">
                <span class="small fw-bold">Q{{ q.number }}</span>
                <div class="btn-group btn-group-sm">
                  <button
                    v-for="opt in ['A', 'B', 'C', 'D']"
                    :key="opt"
                    class="btn px-2"
                    :class="manualGrid[q.number] === opt ? 'btn-success' : 'btn-outline-secondary'"
                    @click="manualGrid[q.number] = opt"
                  >{{ opt }}</button>
                </div>
              </div>
            </div>
          </div>
          <div class="d-flex justify-content-end gap-2">
            <button class="btn btn-outline-secondary btn-sm" @click="manualKeyOpen = false">Cancel</button>
            <button class="btn btn-ef-primary btn-sm" @click="saveManualKey">Apply &amp; Re-score</button>
          </div>
        </div>
      </div>
    </div>
  `,

  setup() {
    const { ref, reactive, computed, onMounted, nextTick } = Vue;
    const route = VueRouter.useRoute();

    const attempts = ref([]);
    const selectedAttemptId = ref(null);
    const detail = ref(null);
    const filter = ref("All");
    const manualKeyOpen = ref(false);
    const manualGrid = reactive({});
    const listRef = ref(null);

    const filteredQuestions = computed(() => {
      if (!detail.value) return [];
      return detail.value.questions.filter((q) => {
        const r = q.response || {};
        if (filter.value === "Wrong") return r.chosen_option && r.is_correct === false;
        if (filter.value === "Skipped") return !r.chosen_option;
        if (filter.value === "Correct") return r.is_correct === true;
        if (filter.value === "Marked") return !!r.marked;
        return true;
      });
    });

    async function loadAttempts() {
      const res = await api.get("/api/attempts");
      attempts.value = (res.attempts || []).filter((a) => a.status === "submitted");
      const qAttempt = parseInt(route.query.attempt, 10);
      if (qAttempt && attempts.value.some((a) => a.id === qAttempt)) {
        selectedAttemptId.value = qAttempt;
      } else if (attempts.value.length > 0) {
        selectedAttemptId.value = attempts.value[0].id;
      }
      if (selectedAttemptId.value) await loadAttempt();
    }

    async function loadAttempt() {
      if (!selectedAttemptId.value) return;
      detail.value = await api.get(`/api/attempts/${selectedAttemptId.value}`);
      await nextTick();
      renderMathIn(listRef.value);
    }

    function statusLabel(q) {
      const r = q.response || {};
      if (!r.chosen_option) return "Skipped";
      if (r.is_correct === true) return "Correct";
      if (r.is_correct === false) return "Wrong";
      return "Attempted";
    }

    function statusChipClass(q) {
      const lbl = statusLabel(q);
      if (lbl === "Correct") return "bg-success";
      if (lbl === "Wrong") return "bg-danger";
      return "bg-secondary";
    }

    function optionHighlight(q, opt) {
      const chosen = q.response?.chosen_option;
      if (q.correct_option === opt) return "border-success bg-success-subtle";
      if (chosen === opt && q.correct_option && chosen !== q.correct_option) return "border-danger bg-danger-subtle";
      return "";
    }

    async function uploadAnswerKeyPdf(e) {
      const f = e.target.files?.[0];
      if (!f) return;
      const fd = new FormData();
      fd.append("file", f);
      try {
        const res = await api.upload(`/api/exams/${detail.value.exam.id}/answer-key`, fd);
        store.toast(`Applied answer key to ${res.updated_questions} questions & re-scored!`, "success");
        await loadAttempts();
      } catch (err) {
        store.toast(err.message, "error");
      }
      e.target.value = "";
    }

    function openManualKeyModal() {
      for (const q of detail.value.questions) {
        manualGrid[q.number] = q.correct_option || "";
      }
      manualKeyOpen.value = true;
    }

    async function saveManualKey() {
      try {
        const res = await api.post(`/api/exams/${detail.value.exam.id}/answer-key`, { answers: manualGrid });
        store.toast(`Updated ${res.updated_questions} answers & re-scored!`, "success");
        manualKeyOpen.value = false;
        await loadAttempts();
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function uploadSolutionsPdf(e) {
      const f = e.target.files?.[0];
      if (!f) return;
      const fd = new FormData();
      fd.append("file", f);
      try {
        const res = await api.upload(`/api/exams/${detail.value.exam.id}/solutions`, fd);
        store.toast(`Mapped solutions for ${res.mapped_count} / ${res.total_questions} questions.`, "success");
        await loadAttempt();
      } catch (err) {
        store.toast(err.message, "error");
      }
      e.target.value = "";
    }

    async function toggleStar(q) {
      try {
        await api.patch(`/api/questions/${q.id}`, { starred: !q.starred });
        q.starred = !q.starred;
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function saveNote(q) {
      try {
        await api.patch(`/api/questions/${q.id}`, { note: q.note });
        store.toast("Note saved.", "success");
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    onMounted(loadAttempts);

    return {
      attempts,
      selectedAttemptId,
      detail,
      filter,
      filteredQuestions,
      manualKeyOpen,
      manualGrid,
      listRef,
      loadAttempt,
      statusLabel,
      statusChipClass,
      optionHighlight,
      uploadAnswerKeyPdf,
      openManualKeyModal,
      saveManualKey,
      uploadSolutionsPdf,
      toggleStar,
      saveNote,
    };
  },
};

