/* Answers & Solutions Exam Detail View (#/solutions/:attemptId) */

const SolutionAttemptView = {
  components: typeof window !== "undefined" && window.EfSolutionQuestionCard
    ? { "ef-solution-question-card": window.EfSolutionQuestionCard }
    : {},
  template: `
    <div id="solutionAttemptRoot">
      <nav aria-label="Breadcrumb" class="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-3">
        <ol class="breadcrumb mb-0 small">
          <li class="breadcrumb-item">
            <router-link to="/solutions" class="text-decoration-none">Answers &amp; Solutions</router-link>
          </li>
          <li class="breadcrumb-item" v-if="localDateStr">
            <router-link :to="'/day/' + localDateStr" class="text-decoration-none">{{ localDateLabel }}</router-link>
          </li>
          <li class="breadcrumb-item active" aria-current="page">{{ detail?.exam?.title || 'Loading...' }}</li>
        </ol>
        <div class="d-flex align-items-center gap-2">
          <select
            aria-label="Select submitted test attempt"
            class="form-select form-select-sm ef-touch-target"
            style="max-width: 280px;"
            :value="currentAttemptId"
            @change="switchAttempt($event.target.value)"
          >
            <option v-if="attempts.length === 0 && detail" :value="detail.attempt.id">{{ detail.exam.title }}</option>
            <option v-for="att in attempts" :key="att.id" :value="att.id">
              {{ att.is_retry ? '[Retry] ' : '' }}{{ att.exam_title }} · {{ att.has_answer_key ? (att.score + '/' + att.max_score) : 'Unscored' }}
            </option>
          </select>
        </div>
      </nav>

      <div v-if="loading && !detail" class="ef-card mb-4">
        <ef-skeleton height="28px" width="45%" class="mb-2" />
        <ef-skeleton height="18px" width="75%" class="mb-3" />
        <ef-skeleton height="120px" />
      </div>

      <div v-else-if="loadError" class="ef-card">
        <ef-empty-state
          kind="exams"
          title="Attempt not found"
          :description="loadError"
          primary-label="Back to Answers & Solutions"
          @primary="$router.push('/solutions')"
        />
      </div>

      <template v-else-if="detail">
        <!-- Header Card -->
        <div ref="solDetailRef" id="solutionsDetailBar" class="ef-card mb-4">
          <div class="d-flex flex-wrap justify-content-between align-items-start gap-3">
            <div class="d-flex align-items-start gap-3">
              <ef-progress-ring
                v-if="accuracyPercent != null"
                :percent="accuracyPercent"
                :size="64"
                :stroke="6"
                :label="accuracyPercent + '%'"
              />
              <div>
                <div class="d-flex flex-wrap align-items-center gap-2 mb-1">
                  <h1 class="h4 mb-0">{{ detail.exam.title }}</h1>
                  <span v-if="detail.attempt.is_retry" class="badge bg-info text-dark">Retry</span>
                  <span class="ef-chip ef-tone-neutral">{{ detail.exam.duration_min || 60 }}m ({{ detail.exam.type }})</span>
                  <span v-if="hasUnverifiedPdfKey" class="badge ef-badge-info">Keys: from PDF, unverified</span>
                  <span v-else-if="detail.attempt.has_answer_key" class="ef-chip ef-tone-success">Keys: verified</span>
                </div>
                <div class="small text-muted" v-if="detail.attempt.has_answer_key">
                  Score: <strong class="text-body ef-tabular">{{ detail.attempt.score }} / {{ detail.attempt.max_score }}</strong>
                  <span v-if="accuracyPercent != null"> · Accuracy: <strong class="text-body ef-tabular">{{ accuracyPercent }}%</strong></span>
                  · Time: <strong class="text-body ef-tabular">{{ formatTimeSpent(detail.attempt.time_spent_sec) }}</strong>
                  · <span class="text-success-emphasis">{{ detail.attempt.correct_count }} Correct</span>
                  · <span class="text-danger-emphasis">{{ detail.attempt.wrong_count }} Wrong</span>
                  · <span>{{ detail.attempt.skipped_count }} Skipped</span>
                  <span v-if="starredCount > 0"> · <span class="text-warning-emphasis">{{ starredCount }} Starred</span></span>
                  <span v-if="detail.attempt.no_key_count > 0" class="ms-1 text-warning-emphasis fw-semibold">
                    · {{ detail.attempt.no_key_count }} Unscored (no key)
                  </span>
                </div>
                <div class="small text-warning fw-semibold" v-else>
                  <i class="bi bi-info-circle me-1"></i>Not scored yet, upload answer key ({{ detail.attempt.attempted_count }}/{{ detail.attempt.total_questions }} attempted)
                </div>
                <div class="d-flex flex-wrap gap-2 mt-2" v-if="detail.section_totals && detail.section_totals.length > 0 && detail.attempt.has_answer_key">
                  <span v-for="st in detail.section_totals" :key="st.subject" class="badge bg-body-secondary text-body border">
                    {{ st.subject }}: {{ st.earned }} / {{ st.max_score }}
                  </span>
                </div>
                <div v-if="pendingSelfReviewCount > 0" class="alert alert-warning py-2 px-3 small mt-2 mb-0 d-flex align-items-center gap-2">
                  <i class="bi bi-pencil-square" aria-hidden="true"></i>
                  <span><strong>{{ pendingSelfReviewCount }}</strong> written answer{{ pendingSelfReviewCount === 1 ? '' : 's' }} need self-review.</span>
                </div>
              </div>
            </div>
            <div class="d-flex flex-wrap gap-2">
              <router-link :to="'/errors/' + detail.attempt.id" class="btn btn-outline-danger btn-sm">
                <i class="bi bi-exclamation-octagon me-1" aria-hidden="true"></i>Open mistakes
              </router-link>
              <label class="btn btn-outline-primary btn-sm mb-0">
                <i class="bi bi-key me-1"></i>Upload Answer Key PDF
                <input type="file" accept=".pdf" class="d-none" @change="uploadAnswerKeyPdf" />
              </label>
              <button class="btn btn-outline-secondary btn-sm" @click="openManualKeyModal">
                <i class="bi bi-grid-3x3-gap me-1"></i>Manual Key Grid
              </button>
              <button type="button" id="reopenAlignKeyBtn" class="btn btn-outline-secondary btn-sm" @click="openAlignModal">
                <i class="bi bi-arrow-left-right me-1" aria-hidden="true"></i>Align Answer Key
              </button>
              <label class="btn btn-ef-primary btn-sm mb-0">
                <i class="bi bi-file-earmark-text me-1"></i>Upload Solutions PDF
                <input type="file" accept=".pdf" class="d-none" @change="uploadSolutionsPdf" />
              </label>
              <button
                v-if="detail.exam?.id"
                id="solutionsDeleteExamBtn"
                type="button"
                class="btn btn-outline-danger btn-sm"
                title="Remove this test from your library, solutions & errors"
                @click="removeCurrentExam"
              >
                <i class="bi bi-trash3 me-1" aria-hidden="true"></i>Remove Test
              </button>
            </div>
          </div>
        </div>

        <!-- Tabs & Search -->
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
          <div class="ef-segmented" role="tablist" aria-label="Filter solutions by result">
            <button
              v-for="tb in resultTabs"
              :key="tb.id"
              type="button"
              role="tab"
              class="ef-segmented-btn"
              :class="{ 'is-active': filter === tb.id }"
              :aria-selected="filter === tb.id ? 'true' : 'false'"
              :aria-label="tb.id"
              @click="filter = tb.id"
            >
              <span>{{ tb.id }} ({{ tb.count }})</span>
            </button>
          </div>
          <div style="min-width: 220px; flex: 1 1 240px; max-width: 340px;">
            <label for="solutionsQuestionSearch" class="visually-hidden">Search questions, answer keys, or explanations</label>
            <input
              id="solutionsQuestionSearch"
              type="search"
              aria-label="Search questions, answer keys, or explanations"
              class="form-control ef-touch-target"
              placeholder="Search questions, keys, or notes..."
              v-model="questionSearch"
            />
          </div>
        </div>

        <div v-if="filteredQuestions.length === 0" class="ef-card">
          <ef-empty-state
            kind="search"
            title="No questions match this filter"
            description="Try switching tabs or clearing the search box."
            primary-label="Show All Questions"
            @primary="filter = 'All'; questionSearch = ''"
          />
        </div>

        <!-- Unchanged Question Cards -->
        <div ref="listRef" id="solutionsQuestionsList" class="d-flex flex-column gap-3">
          <div v-for="q in filteredQuestions" :key="q.id" :id="'sol-q-' + q.id">
            <ef-solution-question-card
              :q="q"
              :exam-id="q.exam_id"
              :exam-title="detail.exam.title"
              :exam-marks-correct="detail.exam.marks_correct ?? 4"
              :attempt-status="detail.attempt.status || 'submitted'"
              :group="questionGroup(q)"
              :self-draft="ensureSelfDraft(q)"
              @toggle-star="toggleStar"
              @save-note="saveNote"
              @override-grade="overrideResponseGrade"
              @accept-alternative="acceptAsAlternative"
              @set-self-score="setSelfScore"
              @save-self-review="saveSelfReview"
            />
          </div>
        </div>
      </template>

      <!-- Manual Answer Key Grid Modal -->
      <div class="ef-modal-backdrop" v-if="manualKeyOpen && detail" @click.self="manualKeyOpen = false" role="dialog" aria-modal="true" aria-label="Manual Answer Key Grid">
        <div class="ef-modal-card shadow-lg" style="max-width: 720px;">
          <div class="d-flex justify-content-between align-items-center mb-3">
            <h2 class="h5 mb-0">Manual Answer Key Grid</h2>
            <button type="button" class="btn-close" aria-label="Close modal" @click="manualKeyOpen = false"></button>
          </div>
          <div class="row g-2 mb-3" style="max-height: 400px; overflow-y: auto;">
            <div class="col-12 col-sm-6" v-for="q in detail.questions" :key="q.id">
              <div class="border rounded p-2 d-flex flex-wrap justify-content-between align-items-center gap-2">
                <span class="small fw-bold">Q{{ q.number }}</span>
                <input
                  v-if="isTypedQ(q)"
                  type="text"
                  class="form-control form-control-sm"
                  style="max-width: 180px;"
                  :aria-label="'Answer key for Q' + q.number"
                  v-model="manualGrid[q.number]"
                  placeholder="e.g. 42 or a ;; b"
                />
                <div v-else class="btn-group btn-group-sm flex-wrap">
                  <button
                    v-for="opt in questionOptionKeys(q)"
                    :key="opt"
                    type="button"
                    class="btn px-2"
                    :class="isGridSelected(q, opt) ? 'btn-success' : 'btn-outline-secondary'"
                    @click="toggleGridOption(q, opt)"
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

      <!-- Reopenable Align Answer Key Modal -->
      <div class="ef-modal-backdrop" v-if="alignModalOpen && detail" @click.self="alignModalOpen = false" role="dialog" aria-modal="true" aria-label="Align Answer Key">
        <div class="ef-modal-card shadow-lg" style="max-width: 920px; width: 96%;">
          <div class="d-flex justify-content-between align-items-center mb-2">
            <h2 class="h5 mb-0">Align Answer Key</h2>
            <button type="button" class="btn-close" aria-label="Close align key modal" @click="alignModalOpen = false"></button>
          </div>
          <div v-if="alignPreview" class="alert alert-info py-2 small mb-2" id="solutionsAlignSummary">
            {{ alignPreview.summary }}
          </div>
          <div class="row g-2 align-items-end mb-2 small">
            <div class="col-12 col-md-4">
              <div class="d-flex gap-3">
                <div class="form-check">
                  <input class="form-check-input" type="radio" id="solStratByNum" value="BY_NUMBER" v-model="alignForm.strategy" @change="refreshAlignPreview" />
                  <label class="form-check-label" for="solStratByNum">By Printed #</label>
                </div>
                <div class="form-check">
                  <input class="form-check-input" type="radio" id="solStratPos" value="POSITIONAL" v-model="alignForm.strategy" @change="refreshAlignPreview" />
                  <label class="form-check-label" for="solStratPos">By Position (1..N)</label>
                </div>
              </div>
            </div>
            <div class="col-4 col-md-2">
              <label for="solAlignShift" class="form-label mb-0">Global Shift</label>
              <input id="solAlignShift" type="number" class="form-control form-control-sm" v-model.number="alignForm.global_shift" @change="refreshAlignPreview" />
            </div>
            <div class="col-8 col-md-4">
              <div class="form-check">
                <input class="form-check-input" type="checkbox" id="solAlignProblemsOnly" v-model="alignProblemsOnly" />
                <label class="form-check-label" for="solAlignProblemsOnly">Problems only</label>
              </div>
            </div>
            <div class="col-12 col-md-2 text-end">
              <label class="btn btn-outline-primary btn-sm mb-0 w-100">
                Load Key PDF
                <input type="file" accept=".pdf" class="d-none" @change="uploadAlignKeyPdf" />
              </label>
            </div>
          </div>
          <div class="table-responsive border rounded mb-3" style="max-height: 360px; overflow-y: auto;">
            <table class="table table-sm table-hover align-middle mb-0 small">
              <thead>
                <tr>
                  <th>Pos</th>
                  <th>Printed</th>
                  <th>Section</th>
                  <th>Stem (first 80 chars)</th>
                  <th>Proposed Key</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in filteredAlignRows" :key="row.position">
                  <td class="fw-bold">{{ row.position }}</td>
                  <td>Q{{ row.source_number }}</td>
                  <td>{{ row.subject }}</td>
                  <td>{{ row.stem_preview }}</td>
                  <td style="width: 150px;">
                    <div class="input-group input-group-sm">
                      <input
                        type="text"
                        class="form-control"
                        :aria-label="'Aligned answer for pos ' + row.position"
                        :value="row.proposed_answer || ''"
                        @change="editAlignRow(row.position, $event.target.value)"
                      />
                      <button type="button" class="btn btn-outline-secondary" title="Mark entry missing" @click="editAlignRow(row.position, '')">&empty;</button>
                    </div>
                  </td>
                  <td>
                    <span class="badge" :class="row.status === 'ok' ? 'ef-badge-ok' : 'ef-badge-warn'">{{ row.status }}</span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div class="d-flex justify-content-end gap-2">
            <button type="button" class="btn btn-outline-secondary btn-sm" @click="alignModalOpen = false">Cancel</button>
            <button type="button" id="applySolutionsAlignBtn" class="btn btn-ef-primary btn-sm" @click="applyAlignModal">Apply &amp; Re-score</button>
          </div>
        </div>
      </div>
    </div>
  `,

  setup() {
    const { ref, reactive, computed, onMounted, watch, nextTick } = Vue;
    const route = VueRouter.useRoute();
    const router = VueRouter.useRouter();

    const loading = ref(true);
    const loadError = ref("");
    const attempts = ref([]);
    const detail = ref(null);
    const filter = ref("All");
    const questionSearch = ref("");
    const manualKeyOpen = ref(false);
    const manualGrid = reactive({});
    const alignModalOpen = ref(false);
    const alignPreview = ref(null);
    const alignProblemsOnly = ref(false);
    const alignForm = reactive({
      strategy: "BY_NUMBER",
      global_shift: 0,
      range_shifts: [],
      overrides: {},
    });
    const listRef = ref(null);
    const solDetailRef = ref(null);
    const selfDrafts = reactive({});

    const OPTION_LETTERS = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"];
    const TYPED_QTYPES = new Set(["numerical", "tita", "fill_blank"]);
    const WRITTEN_QTYPES = new Set(["short_answer", "long_answer"]);

    const currentAttemptId = computed(() => Number(route.params.attemptId) || 0);

    const localDateStr = computed(() => {
      if (detail.value?.attempt?.local_date) return String(detail.value.attempt.local_date);
      const iso = detail.value?.attempt?.submitted_at || detail.value?.attempt?.started_at || "";
      return iso ? String(iso).slice(0, 10) : "";
    });

    const localDateLabel = computed(() => {
      if (!localDateStr.value) return "";
      const [y, m, d] = localDateStr.value.split("-").map(Number);
      if (!y || !m || !d) return localDateStr.value;
      try {
        return new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" }).format(new Date(Date.UTC(y, m - 1, d)));
      } catch (_) {
        return localDateStr.value;
      }
    });

    const accuracyPercent = computed(() => {
      const a = detail.value?.attempt;
      if (!a || !a.has_answer_key) return null;
      const ms = Number(a.max_score || 0);
      if (ms > 0) return Math.max(0, Math.min(100, Math.round((Number(a.score || 0) / ms) * 100)));
      const tot = Number(a.correct_count || 0) + Number(a.wrong_count || 0);
      if (tot > 0) return Math.round((Number(a.correct_count || 0) / tot) * 100);
      return null;
    });

    const hasUnverifiedPdfKey = computed(() => {
      if (!detail.value) return false;
      if (detail.value.exam?.key_meta?.unverified) return true;
      return (detail.value.questions || []).some((q) => q.answer_source === "pdf_unverified");
    });

    const groupsById = computed(() => {
      const map = {};
      for (const g of detail.value?.groups || []) {
        if (!g) continue;
        if (g.group_id) map[g.group_id] = g;
        if (g.group_key) map[g.group_key] = g;
        if (g.id != null) map[g.id] = g;
      }
      return map;
    });

    function questionGroup(q) {
      if (!q) return null;
      if (q.group_id && groupsById.value[q.group_id]) return groupsById.value[q.group_id];
      const p = (q.passage || "").trim();
      if (!p) return null;
      return {
        id: q.group_id || `p-${q.id}`,
        group_id: q.group_id || `p-${q.id}`,
        title: "",
        content: p,
        content_format: q.content_format || "md",
        figures: [],
      };
    }

    const pendingSelfReviewCount = computed(() => {
      return (detail.value?.questions || []).filter(
        (q) => WRITTEN_QTYPES.has(q.question_type) && q.response?.review_status === "pending"
      ).length;
    });

    const starredCount = computed(() => (detail.value?.questions || []).filter((q) => q.starred).length);

    function matchTab(q, tabId) {
      const r = q.response || {};
      if (tabId === "All") return true;
      if (tabId === "Wrong") return Boolean((r.chosen_option || r.answer_text) && r.is_correct === false);
      if (tabId === "Skipped") return !r.chosen_option && !r.answer_text;
      if (tabId === "Correct") return r.is_correct === true;
      if (tabId === "Starred") return Boolean(q.starred);
      if (tabId === "Marked") return Boolean(r.marked);
      if (tabId === "Needs Review") return Boolean(WRITTEN_QTYPES.has(q.question_type) && r.review_status === "pending");
      return true;
    }

    const resultTabs = computed(() => {
      const qs = detail.value?.questions || [];
      const ids = ["All", "Wrong", "Skipped", "Correct", "Starred", "Marked", "Needs Review"];
      return ids.map((id) => ({ id, count: qs.filter((q) => matchTab(q, id)).length }));
    });

    const filteredQuestions = computed(() => {
      if (!detail.value) return [];
      const qSearch = questionSearch.value.trim().toLowerCase();
      return detail.value.questions.filter((q) => {
        if (!matchTab(q, filter.value)) return false;
        if (qSearch) {
          const optsStr = q.options ? Object.values(q.options).join(" ") : "";
          const accStr = Array.isArray(q.accepted_answers) ? JSON.stringify(q.accepted_answers) : "";
          const hay = `${q.number} ${q.subject || ""} ${q.topic || ""} ${q.text || ""} ${optsStr} ${q.correct_option || ""} ${accStr} ${q.explanation || ""} ${q.model_answer || ""} ${q.note || ""}`.toLowerCase();
          if (!hay.includes(qSearch)) return false;
        }
        return true;
      });
    });

    const filteredAlignRows = computed(() => {
      const rows = alignPreview.value?.rows || [];
      if (alignProblemsOnly.value) return rows.filter((r) => r.status !== "ok");
      return rows;
    });

    function formatTimeSpent(sec) {
      const s = Math.max(0, Number(sec || 0));
      const m = Math.floor(s / 60);
      const r = s % 60;
      if (m >= 60) {
        const h = Math.floor(m / 60);
        return `${h}h ${m % 60}m`;
      }
      return `${m}m ${r}s`;
    }

    async function loadData() {
      const aid = currentAttemptId.value;
      if (!aid) {
        loadError.value = "Invalid attempt link.";
        loading.value = false;
        return;
      }
      loading.value = true;
      loadError.value = "";
      try {
        const [det, listRes] = await Promise.all([
          api.get(`/api/attempts/${aid}`),
          api.get("/api/attempts").catch(() => ({ attempts: [] })),
        ]);
        detail.value = det;
        attempts.value = (listRes.attempts || []).filter((a) => a.status === "submitted");
        if (route.query.tab && resultTabs.value.some((t) => t.id.toLowerCase() === String(route.query.tab).toLowerCase())) {
          const hit = resultTabs.value.find((t) => t.id.toLowerCase() === String(route.query.tab).toLowerCase());
          if (hit) filter.value = hit.id;
        }
        await nextTick();
        renderMathIn(listRef.value);
        if (route.query.q) {
          const target = document.getElementById(`sol-q-${route.query.q}`);
          if (target) target.scrollIntoView({ behavior: "smooth", block: "center" });
        }
      } catch (err) {
        detail.value = null;
        loadError.value = err?.message || "Attempt could not be loaded.";
      } finally {
        loading.value = false;
      }
    }

    function switchAttempt(newId) {
      const nid = Number(newId);
      if (nid && nid !== currentAttemptId.value) {
        router.push(`/solutions/${nid}`);
      }
    }

    function ensureSelfDraft(q) {
      if (!selfDrafts[q.id]) {
        const existing = Array.isArray(q.response?.self_scores) ? q.response.self_scores : [];
        const byIdx = {};
        for (const item of existing) {
          if (item && typeof item === "object" && typeof item.index === "number") {
            byIdx[item.index] = item.checked ? Number(item.marks ?? 0) : 0;
          }
        }
        const len = Math.max(1, (q.rubric || []).length);
        const arr = [];
        for (let i = 0; i < len; i++) {
          const val = byIdx[i] !== undefined ? byIdx[i] : Number(existing[i] ?? 0);
          arr.push(Number.isNaN(val) ? 0 : val);
        }
        selfDrafts[q.id] = arr;
      }
      return selfDrafts[q.id];
    }

    function setSelfScore(q, idx, val, maxVal) {
      const arr = ensureSelfDraft(q);
      let num = parseFloat(val);
      if (Number.isNaN(num) || num < 0) num = 0;
      if (maxVal != null && num > Number(maxVal)) num = Number(maxVal);
      arr[idx] = num;
    }

    async function saveSelfReview(q) {
      if (!q?.response?.id || !detail.value?.attempt?.id) return;
      try {
        const rawArr = ensureSelfDraft(q);
        const selfScores = rawArr.map((val, idx) => {
          const num = Math.max(0, Number(val || 0));
          return { index: idx, checked: num > 0, marks: num };
        });
        await api.post(`/api/attempts/${detail.value.attempt.id}/responses/${q.response.id}/self-review`, {
          self_scores: selfScores,
          review_status: "done",
        });
        store.toast("Self-review saved & attempt score updated.", "success");
        delete selfDrafts[q.id];
        await loadData();
      } catch (err) {
        store.toast(err.message || "Could not save self-review.", "error");
      }
    }

    async function overrideResponseGrade(q, nextVal) {
      if (!q?.response?.id || !detail.value?.attempt?.id) return;
      try {
        await api.post(`/api/attempts/${detail.value.attempt.id}/responses/${q.response.id}/override`, {
          override_correct: nextVal,
        });
        store.toast(nextVal === null ? "Override cleared." : "Grade override applied.", "success");
        await loadData();
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function acceptAsAlternative(q) {
      if (!q?.id || !q?.response?.chosen_option) return;
      try {
        const parts = String(q.response.chosen_option).split(/\s*;;\s*/);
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
        store.toast("Added to accepted alternatives and re-scored!", "success");
        await loadData();
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    function isTypedQ(q) {
      return Boolean(q && TYPED_QTYPES.has(q.question_type));
    }

    function questionOptionKeys(q) {
      const opts = q?.options || {};
      const keys = Object.keys(opts)
        .filter((k) => OPTION_LETTERS.includes(k))
        .sort((a, b) => OPTION_LETTERS.indexOf(a) - OPTION_LETTERS.indexOf(b));
      if (keys.length > 0) return keys;
      if (q && !TYPED_QTYPES.has(q.question_type) && !WRITTEN_QTYPES.has(q.question_type)) {
        return OPTION_LETTERS.slice(0, 4);
      }
      return [];
    }

    function isGridSelected(q, opt) {
      const val = manualGrid[q.number] || "";
      if (q.question_type === "multiple_correct") {
        return String(val).split(",").map((s) => s.trim().toUpperCase()).includes(opt);
      }
      return String(val).trim().toUpperCase() === opt;
    }

    function toggleGridOption(q, opt) {
      if (q.question_type === "multiple_correct") {
        const cur = String(manualGrid[q.number] || "")
          .split(",")
          .map((s) => s.trim().toUpperCase())
          .filter(Boolean);
        const idx = cur.indexOf(opt);
        if (idx >= 0) cur.splice(idx, 1);
        else cur.push(opt);
        cur.sort((a, b) => OPTION_LETTERS.indexOf(a) - OPTION_LETTERS.indexOf(b));
        manualGrid[q.number] = cur.join(",");
      } else {
        manualGrid[q.number] = opt;
      }
    }

    async function uploadAnswerKeyPdf(e) {
      const f = e.target.files?.[0];
      if (!f || !detail.value?.exam?.id) return;
      const fd = new FormData();
      fd.append("file", f);
      try {
        const res = await api.upload(`/api/exams/${detail.value.exam.id}/answer-key`, fd);
        store.toast(`Applied answer key to ${res.updated_questions} questions & re-scored!`, "success");
        await loadData();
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
        await loadData();
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function uploadSolutionsPdf(e) {
      const f = e.target.files?.[0];
      if (!f || !detail.value?.exam?.id) return;
      const fd = new FormData();
      fd.append("file", f);
      try {
        const res = await api.upload(`/api/exams/${detail.value.exam.id}/solutions`, fd);
        store.toast(`Mapped solutions for ${res.mapped_count} / ${res.total_questions} questions.`, "success");
        await loadData();
      } catch (err) {
        store.toast(err.message, "error");
      }
      e.target.value = "";
    }

    async function toggleStar(q) {
      try {
        await api.patch(`/api/questions/${q.id}`, { starred: !q.starred });
        q.starred = !q.starred;
        if (store.user?.id && typeof localDb !== "undefined" && localDb.clearSwrCache) {
          localDb.clearSwrCache(store.user.id).catch(() => {});
        }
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

    async function refreshAlignPreview() {
      if (!detail.value?.exam?.id) return;
      try {
        const res = await api.post(`/api/exams/${detail.value.exam.id}/align-key`, {
          strategy: alignForm.strategy,
          global_shift: alignForm.global_shift,
          range_shifts: alignForm.range_shifts,
          overrides: alignForm.overrides,
          preview: true,
        });
        alignPreview.value = res.alignment;
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function openAlignModal() {
      const km = detail.value?.exam?.key_meta || {};
      alignForm.strategy = km.strategy === "POSITIONAL" ? "POSITIONAL" : "BY_NUMBER";
      alignForm.global_shift = 0;
      alignForm.range_shifts = [];
      Object.keys(alignForm.overrides).forEach((k) => delete alignForm.overrides[k]);
      alignProblemsOnly.value = false;
      alignModalOpen.value = true;
      await refreshAlignPreview();
    }

    async function editAlignRow(pos, val) {
      alignForm.overrides[String(pos)] = String(val || "").trim();
      await refreshAlignPreview();
    }

    async function uploadAlignKeyPdf(e) {
      const f = e.target.files?.[0];
      if (!f || !detail.value?.exam?.id) return;
      const fd = new FormData();
      fd.append("file", f);
      try {
        const res = await api.upload(`/api/exams/${detail.value.exam.id}/align-key`, fd);
        alignPreview.value = res.alignment;
        if (res.alignment?.recommended_strategy) {
          alignForm.strategy = res.alignment.recommended_strategy;
        }
        store.toast("Loaded key entries for alignment.", "info");
      } catch (err) {
        store.toast(err.message, "error");
      }
      e.target.value = "";
    }

    async function applyAlignModal() {
      if (!detail.value?.exam?.id) return;
      try {
        const res = await api.post(`/api/exams/${detail.value.exam.id}/align-key`, {
          strategy: alignForm.strategy,
          global_shift: alignForm.global_shift,
          range_shifts: alignForm.range_shifts,
          overrides: alignForm.overrides,
          preview: false,
          mark_verified: true,
        });
        alignModalOpen.value = false;
        store.toast(`Aligned ${res.updated_questions} answers & re-scored!`, "success");
        await loadData();
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function removeCurrentExam() {
      const exId = detail.value?.exam?.id;
      const exTitle = detail.value?.exam?.title || "test";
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
        });
        router.push("/solutions");
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    onMounted(loadData);
    watch(() => route.params.attemptId, () => loadData());

    return {
      loading,
      loadError,
      attempts,
      currentAttemptId,
      switchAttempt,
      detail,
      localDateStr,
      localDateLabel,
      accuracyPercent,
      starredCount,
      hasUnverifiedPdfKey,
      questionGroup,
      pendingSelfReviewCount,
      resultTabs,
      filter,
      questionSearch,
      filteredQuestions,
      listRef,
      solDetailRef,
      formatTimeSpent,
      ensureSelfDraft,
      setSelfScore,
      saveSelfReview,
      overrideResponseGrade,
      acceptAsAlternative,
      isTypedQ,
      questionOptionKeys,
      isGridSelected,
      toggleGridOption,
      manualKeyOpen,
      manualGrid,
      openManualKeyModal,
      saveManualKey,
      alignModalOpen,
      alignPreview,
      alignProblemsOnly,
      alignForm,
      filteredAlignRows,
      openAlignModal,
      refreshAlignPreview,
      editAlignRow,
      uploadAlignKeyPdf,
      applyAlignModal,
      uploadAnswerKeyPdf,
      uploadSolutionsPdf,
      toggleStar,
      saveNote,
      removeCurrentExam,
    };
  },
};
if (typeof window !== "undefined") window.SolutionAttemptView = SolutionAttemptView;

