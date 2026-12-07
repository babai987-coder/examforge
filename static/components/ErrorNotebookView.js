/* Section 4: Error Analysis (Mistake Notebook) */

const ErrorNotebookView = {
  template: `
    <div>
      <div class="d-flex flex-wrap justify-content-between align-items-center gap-3 mb-4 no-print">
        <div>
          <h1 class="h2 mb-1">Error Analysis Notebook</h1>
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
            <input type="search" aria-label="Search question or note" class="form-control form-control-sm" placeholder="Search question or note..." v-model="searchText" @input="loadErrors" />
          </div>
          <div class="col-6 col-md-3">
            <select aria-label="Filter by subject" class="form-select form-select-sm" v-model="filterSubject" @change="loadErrors">
              <option value="">All Subjects</option>
              <option v-for="s in availableSubjects" :key="s" :value="s">{{ s }}</option>
            </select>
          </div>
          <div class="col-6 col-md-3">
            <select aria-label="Filter by reason tag" class="form-select form-select-sm" v-model="filterTag" @change="loadErrors">
              <option value="">All Reason Tags</option>
              <option v-for="tag in reasonTags" :key="tag" :value="tag">{{ tag }}</option>
            </select>
          </div>
          <div class="col-12 col-md-2">
            <select aria-label="Filter by mastery status" class="form-select form-select-sm" v-model="filterStatus" @change="loadErrors">
              <option value="">All Status</option>
              <option value="Unresolved">Unresolved</option>
              <option value="Revised">Revised</option>
              <option value="Mastered">Mastered</option>
            </select>
          </div>
        </div>
        <div class="row g-2 mt-1">
          <div class="col-6 col-md-4">
            <input type="text" aria-label="Filter by topic path" class="form-control form-control-sm" placeholder="Topic path prefix (e.g. Deep Learning / CNN)" v-model="filterTopicPath" @input="loadErrors" />
          </div>
          <div class="col-6 col-md-3">
            <input type="text" aria-label="Filter by question tag" class="form-control form-control-sm" placeholder="Tag (e.g. optimizer)" v-model="filterQTag" @input="loadErrors" />
          </div>
          <div class="col-6 col-md-2">
            <input type="number" aria-label="Filter by year" class="form-control form-control-sm" placeholder="Year" v-model="filterYear" @input="loadErrors" />
          </div>
          <div class="col-6 col-md-3">
            <input type="text" aria-label="Filter by source" class="form-control form-control-sm" placeholder="Source filter" v-model="filterSource" @input="loadErrors" />
          </div>
        </div>
      </div>

      <!-- Empty State -->
      <div v-if="!loading && errors.length === 0" class="ef-card text-center py-5">
        <i class="bi bi-journal-check fs-1 text-success d-block mb-2"></i>
        <h2 class="h5">No Errors Found</h2>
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
              <span
                v-if="err.question?.low_confidence"
                class="badge ef-badge-warn"
                :title="(err.question?.parse_warnings && err.question.parse_warnings.length) ? err.question.parse_warnings.join('; ') : 'Parsed with low confidence during import'"
              ><i class="bi bi-exclamation-triangle-fill me-1" aria-hidden="true"></i>Low Confidence</span>
            </div>
            <div class="d-flex align-items-center gap-2 no-print">
              <select :aria-label="'Reason tag for Q' + (err.question?.number || '')" class="form-select form-select-sm" style="width: auto;" v-model="err.reason_tag" @change="updateEntry(err)">
                <option value="">Reason Tag...</option>
                <option v-for="tag in reasonTags" :key="tag" :value="tag">{{ tag }}</option>
              </select>
              <select :aria-label="'Mastery status for Q' + (err.question?.number || '')" class="form-select form-select-sm" style="width: auto;" v-model="err.status" @change="updateEntry(err)">
                <option value="Unresolved">Unresolved</option>
                <option value="Revised">Revised</option>
                <option value="Mastered">Mastered</option>
              </select>
            </div>
          </div>

          <div class="fw-medium mb-2">
            <div class="mb-1">
              <strong>Q{{ err.question?.number }}.</strong>
              <span
                v-if="err.question?.source_number && err.question.source_number !== err.question.number"
                class="badge bg-body-secondary text-body border ms-1 me-1"
              >printed as Q{{ err.question.source_number }}</span>
              <span v-if="err.question?.topic_path" class="badge bg-secondary-subtle text-body border ms-1">{{ err.question.topic_path }}</span>
            </div>
            <ef-rich
              :content="err.question?.text || ''"
              :content-format="err.question?.content_format || 'plain'"
              :question-id="'err-' + err.id"
              scope="stem"
              :figures="err.question?.figures || []"
            />
          </div>

          <div class="row g-2 mb-2" v-if="questionOptionKeys(err.question).length > 0">
            <div class="col-md-6" v-for="opt in questionOptionKeys(err.question)" :key="opt">
              <div class="p-2 rounded border small d-flex align-items-start gap-2" :class="errorOptionClass(err, opt)">
                <strong>{{ opt }})</strong>
                <div class="flex-grow-1">
                  <ef-rich
                    :content="err.question.options[opt]"
                    :content-format="err.question?.content_format || 'plain'"
                    :question-id="'err-' + err.id + '-opt-' + opt"
                    scope="option"
                    :figures="err.question?.figures || []"
                  />
                </div>
              </div>
            </div>
          </div>

          <div class="d-flex flex-wrap gap-3 small mb-2">
            <span>
              Your answer:
              <strong class="text-danger-emphasis ef-mono">{{ err.chosen_option || 'Skipped' }}</strong>
            </span>
            <span>
              Correct answer(s):
              <strong class="text-success-emphasis ef-mono">{{ formatAcceptedErr(err) }}</strong>
            </span>
            <span class="text-muted">Retries: {{ err.times_retried }}</span>
          </div>

          <div class="d-flex flex-wrap gap-2 mb-2 no-print" v-if="err.response_id && err.attempt_id">
            <button
              type="button"
              class="btn btn-outline-success btn-sm"
              @click="overrideErrorGrade(err, true)"
            >Mark my answer correct</button>
            <button
              v-if="isTypedErr(err) && err.chosen_option"
              type="button"
              class="btn btn-outline-primary btn-sm"
              @click="acceptErrorAlternative(err)"
            >Add my answer as an accepted alternative</button>
          </div>

          <div v-if="err.question?.model_answer" class="p-2 rounded bg-body-tertiary border small mb-2">
            <strong>Model Answer:</strong>
            <ef-rich
              :content="err.question.model_answer"
              content-format="md"
              :question-id="'err-' + err.id + '-model'"
              scope="model_answer"
              :figures="err.question?.figures || []"
            />
          </div>

          <div v-if="err.question?.explanation" class="p-2 rounded bg-body-tertiary border small mb-2">
            <strong>Explanation:</strong>
            <ef-rich
              :content="err.question.explanation"
              :content-format="err.question?.content_format || 'plain'"
              :question-id="'err-' + err.id + '-exp'"
              scope="explanation"
              :figures="err.question?.figures || []"
            />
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
    const filterTopicPath = ref("");
    const filterQTag = ref("");
    const filterYear = ref("");
    const filterSource = ref("");
    const loading = ref(true);
    const errors = ref([]);
    const visibleCount = ref(25);
    const errListRef = ref(null);

    const visibleErrors = computed(() => errors.value.slice(0, visibleCount.value));

    const reasonTags = ["Concept gap", "Silly mistake", "Calculation error", "Time pressure", "Guess"];

    const OPTION_LETTERS = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"];
    const TYPED_QTYPES = new Set(["numerical", "tita", "fill_blank"]);

    function isTypedErr(err) {
      return Boolean(err?.question && TYPED_QTYPES.has(err.question.question_type));
    }

    function formatAcceptedErr(err) {
      const q = err?.question;
      if (!q) return "—";
      const acc = Array.isArray(q.accepted_answers) && q.accepted_answers.length ? q.accepted_answers : null;
      if (acc) {
        if (acc.length === 1) return acc[0].join(" | ");
        return acc.map((g, idx) => `Blank ${idx + 1}: ${g.join(" | ")}`).join(" ;; ");
      }
      return q.correct_option || "—";
    }

    async function overrideErrorGrade(err, nextVal) {
      if (!err?.response_id || !err?.attempt_id) return;
      try {
        await api.post(`/api/attempts/${err.attempt_id}/responses/${err.response_id}/override`, {
          override_correct: nextVal,
        });
        store.toast("Marked correct & updated score!", "success");
        await loadErrors();
      } catch (e) {
        store.toast(e.message, "error");
      }
    }

    async function acceptErrorAlternative(err) {
      const q = err?.question;
      if (!q?.id || !err?.chosen_option) return;
      try {
        const parts = String(err.chosen_option).split(/\s*;;\s*/);
        const totalBlanks = Math.max(1, Number(q.blank_count || 1));
        for (let idx = 0; idx < totalBlanks; idx++) {
          const val = (parts[idx] || "").trim();
          if (val) {
            await api.post(`/api/questions/${q.id}/accept-alternative`, {
              blank_index: idx,
              answer: val,
            });
          }
        }
        store.toast("Added to accepted alternatives & re-scored!", "success");
        await loadErrors();
      } catch (e) {
        store.toast(e.message, "error");
      }
    }

    function questionOptionKeys(q) {
      const opts = q?.options || {};
      return Object.keys(opts)
        .filter((k) => OPTION_LETTERS.includes(k))
        .sort((a, b) => OPTION_LETTERS.indexOf(a) - OPTION_LETTERS.indexOf(b));
    }

    function errorOptionClass(err, opt) {
      const correct = String(err.question?.correct_option || "");
      const chosen = String(err.chosen_option || "");
      const qtype = err.question?.question_type || "single_correct";
      const cSet = qtype === "multiple_correct" ? correct.split(",").map((s) => s.trim()) : [correct];
      const uSet = qtype === "multiple_correct" ? chosen.split(",").map((s) => s.trim()) : [chosen];
      if (correct && cSet.includes(opt)) return "border-success bg-success-subtle";
      if (chosen && uSet.includes(opt) && correct && !cSet.includes(opt)) return "border-danger bg-danger-subtle";
      return "";
    }

    const availableSubjects = computed(() => {
      const set = new Set(errors.value.map((e) => e.question?.subject).filter(Boolean));
      return Array.from(set).sort();
    });

    const unresolvedCount = computed(() => errors.value.filter((e) => e.status !== "Mastered").length);

    async function loadErrors() {
      const uid = store.user?.id;
      const isDefaultFilter = !filterSubject.value && !filterTag.value && !filterStatus.value &&
        !filterTopicPath.value.trim() && !filterQTag.value.trim() && !String(filterYear.value || "").trim() &&
        !filterSource.value.trim() && !searchText.value.trim() && !dueTodayOnly.value;
      const cacheKey = `errors:default:${activeType.value}`;
      let usedSwr = false;
      if (isDefaultFilter && uid && typeof localDb !== "undefined" && localDb.getSwrCache) {
        const cached = await localDb.getSwrCache(uid, cacheKey);
        if (cached && Array.isArray(cached.errors)) {
          errors.value = cached.errors;
          loading.value = false;
          usedSwr = true;
        }
      }
      if (!usedSwr) loading.value = true;
      try {
        const params = new URLSearchParams({ type: activeType.value });
        if (filterSubject.value) params.set("subject", filterSubject.value);
        if (filterTag.value) params.set("tag", filterTag.value);
        if (filterStatus.value) params.set("status", filterStatus.value);
        if (filterTopicPath.value.trim()) params.set("topic_path", filterTopicPath.value.trim());
        if (filterQTag.value.trim()) params.set("qtag", filterQTag.value.trim());
        if (String(filterYear.value || "").trim()) params.set("year", String(filterYear.value).trim());
        if (filterSource.value.trim()) params.set("source", filterSource.value.trim());
        if (searchText.value.trim()) params.set("q", searchText.value.trim());
        if (dueTodayOnly.value) params.set("due_today", "1");

        const res = await api.get(`/api/errors?${params.toString()}`);
        errors.value = res.errors || [];
        loading.value = false;
        if (isDefaultFilter && uid && typeof localDb !== "undefined" && localDb.setSwrCache) {
          localDb.setSwrCache(uid, cacheKey, res).catch(() => {});
        }
        await nextTick();
        renderMathIn(errListRef.value);
      } catch (err) {
        if (!usedSwr) store.toast(err.message, "error");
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
      filterTopicPath,
      filterQTag,
      filterYear,
      filterSource,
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
      questionOptionKeys,
      errorOptionClass,
      isTypedErr,
      formatAcceptedErr,
      overrideErrorGrade,
      acceptErrorAlternative,
    };
  },
};
if (typeof window !== "undefined") window.ErrorNotebookView = ErrorNotebookView;

