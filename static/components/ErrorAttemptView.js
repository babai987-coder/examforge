/* Error Analysis Exam Detail View (#/errors/:attemptId) */

const ErrorAttemptView = {
  components: typeof window !== "undefined" && window.EfErrorQuestionCard
    ? { "ef-error-question-card": window.EfErrorQuestionCard }
    : {},
  template: `
    <div id="errorAttemptRoot" class="pb-5">
      <nav aria-label="Breadcrumb" class="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-3 no-print">
        <ol class="breadcrumb mb-0 small">
          <li class="breadcrumb-item">
            <router-link to="/errors" class="text-decoration-none">Error Analysis</router-link>
          </li>
          <li class="breadcrumb-item" v-if="localDateStr">
            <router-link :to="'/day/' + localDateStr" class="text-decoration-none">{{ localDateLabel }}</router-link>
          </li>
          <li class="breadcrumb-item active" aria-current="page">{{ detail?.exam?.title || 'Loading...' }}</li>
        </ol>
        <div class="d-flex gap-2">
          <router-link v-if="detail" :to="'/solutions/' + detail.attempt.id" class="btn btn-outline-secondary btn-sm">
            Open solutions
          </router-link>
        </div>
      </nav>

      <div v-if="loading && !detail" class="ef-card mb-4">
        <ef-skeleton height="28px" width="45%" class="mb-2" />
        <ef-skeleton height="18px" width="75%" class="mb-3" />
        <ef-skeleton height="120px" />
      </div>

      <div v-else-if="loadError" class="ef-card">
        <ef-empty-state
          kind="errors"
          title="Attempt not found"
          :description="loadError"
          primary-label="Back to Error Analysis"
          @primary="$router.push('/errors')"
        />
      </div>

      <template v-else-if="detail">
        <div class="ef-card mb-4 no-print">
          <div class="d-flex flex-wrap justify-content-between align-items-start gap-3">
            <div>
              <div class="d-flex flex-wrap align-items-center gap-2 mb-1">
                <h1 class="h4 mb-0">{{ detail.exam.title }}</h1>
                <span class="ef-chip ef-tone-neutral">{{ detail.exam.duration_min || 60 }}m ({{ detail.exam.type }})</span>
                <span v-if="detail.attempt.is_retry" class="badge bg-info text-dark">Retry</span>
              </div>
              <div class="d-flex flex-wrap gap-2 small mt-2">
                <span class="ef-chip ef-tone-danger ef-tabular">{{ mistakeItems.length }} Mistakes</span>
                <span class="ef-chip ef-tone-warning ef-tabular">{{ starredItems.length }} Starred</span>
                <span class="ef-chip ef-tone-neutral ef-tabular">{{ skippedItems.length }} Skipped</span>
              </div>
            </div>
            <div class="d-flex flex-wrap gap-2">
              <button
                type="button"
                class="btn btn-outline-secondary btn-sm ef-touch-target"
                :disabled="reviewableForRetry.length === 0"
                @click="startFlashReview"
              >
                <i class="bi bi-card-checklist me-1" aria-hidden="true"></i>Review one by one
              </button>
              <button
                type="button"
                data-testid="retry-attempt-btn"
                class="btn btn-ef-primary ef-touch-target"
                :disabled="reviewableForRetry.length === 0"
                @click="startRetryExam"
              >
                <i class="bi bi-arrow-repeat me-1" aria-hidden="true"></i>Practice these mistakes ({{ reviewableForRetry.length }})
              </button>
              <button
                v-if="detail.exam?.id"
                type="button"
                class="btn btn-outline-danger btn-sm ef-touch-target"
                @click="removeCurrentExam"
              >
                <i class="bi bi-trash3 me-1" aria-hidden="true"></i>Remove Test
              </button>
            </div>
          </div>
        </div>

        <!-- Tabs & Search -->
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3 no-print">
          <div class="ef-segmented" role="tablist" aria-label="Filter attempt questions">
            <button
              v-for="tb in tabs"
              :key="tb.id"
              type="button"
              role="tab"
              class="ef-segmented-btn"
              :class="{ 'is-active': activeTab === tb.id }"
              :aria-selected="activeTab === tb.id ? 'true' : 'false'"
              :aria-label="tb.id"
              @click="activeTab = tb.id"
            >
              <span>{{ tb.id }} ({{ tb.count }})</span>
            </button>
          </div>
          <div style="min-width: 220px; flex: 1 1 240px; max-width: 340px;">
            <label for="errAttemptSearchInput" class="visually-hidden">Search question or note</label>
            <input
              id="errAttemptSearchInput"
              type="search"
              aria-label="Search question or note"
              class="form-control ef-touch-target"
              placeholder="Search questions, explanations, notes..."
              v-model="searchText"
            />
          </div>
        </div>

        <div v-if="activeTab === 'Skipped'" class="alert alert-secondary small py-2 mb-3">
          <i class="bi bi-info-circle me-1" aria-hidden="true"></i>
          Skipped, not included in the summary or takeaways.
        </div>

        <div v-if="filteredItems.length === 0" class="ef-card">
          <ef-empty-state
            kind="errors"
            :title="'No ' + activeTab.toLowerCase() + ' questions'"
            description="Switch tabs or return to Error Analysis timeline."
            primary-label="View All"
            @primary="activeTab = 'All'; searchText = ''"
          />
        </div>

        <div ref="listRef" id="errorAttemptCardsList" class="d-flex flex-column gap-3">
          <ef-error-question-card
            v-for="item in filteredItems"
            :key="itemKey(item)"
            :err="item"
            :err-key-str="itemKey(item)"
            :group="itemGroup(item)"
            :expanded="Boolean(expandedIds[itemKey(item)])"
            :show-review-tools="activeTab !== 'Skipped' && !item.is_skipped"
            @toggle-expand="(k) => { expandedIds[k] = !expandedIds[k]; }"
            @update-entry="updateEntry"
            @override-grade="overrideErrorGrade"
            @accept-alternative="acceptErrorAlternative"
          />
        </div>
      </template>

      <!-- ONE-BY-ONE QUICK REVIEW MODAL -->
      <div
        v-if="flashOpen && activeFlashErr"
        class="modal d-block no-print"
        style="background: rgba(15, 23, 42, 0.72); z-index: 1080;"
        role="dialog"
        aria-modal="true"
        aria-label="Quick Review Mode"
      >
        <div class="modal-dialog modal-dialog-centered modal-lg">
          <div class="modal-content">
            <div class="modal-header">
              <div>
                <h2 class="modal-title h5 fw-bold mb-0">Quick Review ({{ flashIdx + 1 }} of {{ reviewableForRetry.length }})</h2>
                <div class="ef-text-secondary">{{ detail?.exam?.title }} &middot; {{ activeFlashErr.question?.subject || 'General' }}</div>
              </div>
              <button type="button" class="btn-close" aria-label="Close review mode" @click="flashOpen = false"></button>
            </div>
            <div class="modal-body">
              <div v-if="itemGroup(activeFlashErr)" class="mb-3 p-3 rounded-3 border bg-body-tertiary" data-testid="flash-shared-context">
                <div class="fw-semibold small text-uppercase text-muted mb-1">
                  {{ itemGroup(activeFlashErr).title || 'Shared Context / Paragraph / Dataset' }}
                </div>
                <ef-rich
                  :content="itemGroup(activeFlashErr).content || ''"
                  :content-format="itemGroup(activeFlashErr).content_format || 'md'"
                  :question-id="'flash-grp-' + itemKey(activeFlashErr)"
                  scope="group"
                  :figures="itemGroup(activeFlashErr).figures || []"
                />
              </div>
              <ef-rich
                :content="activeFlashErr.question?.text || ''"
                :content-format="activeFlashErr.question?.content_format || 'plain'"
                :question-id="'flash-' + itemKey(activeFlashErr)"
                scope="stem"
                :figures="activeFlashErr.question?.figures || []"
              />
              <div class="mt-3">
                <button v-if="!flashRevealed" type="button" class="btn btn-ef-primary ef-touch-target" @click="flashRevealed = true">
                  Reveal Answer &amp; Explanation
                </button>
                <div v-else class="p-3 rounded-3 border bg-body-tertiary">
                  <div class="d-flex flex-wrap gap-2 mb-2 small">
                    <span v-if="activeFlashErr.chosen_option || activeFlashErr.answer_text" class="ef-chip ef-mono ef-tone-danger">
                      Your answer: {{ activeFlashErr.chosen_option || activeFlashErr.answer_text }}
                    </span>
                    <span class="ef-chip ef-tone-success ef-mono">Correct: {{ activeFlashErr.question?.correct_option || '—' }}</span>
                  </div>
                  <ef-rich
                    v-if="activeFlashErr.question?.explanation"
                    :content="activeFlashErr.question.explanation"
                    :content-format="activeFlashErr.question?.content_format || 'plain'"
                    :question-id="'flash-exp-' + activeFlashErr.question_id"
                    scope="explanation"
                    :figures="activeFlashErr.question?.figures || []"
                  />
                </div>
              </div>
            </div>
            <div class="modal-footer justify-content-between flex-wrap gap-2">
              <div class="d-flex gap-2">
                <button type="button" class="btn btn-outline-secondary btn-sm ef-touch-target" :disabled="flashIdx === 0" @click="flashIdx--; flashRevealed = false">Prev</button>
                <button type="button" class="btn btn-outline-secondary btn-sm ef-touch-target" :disabled="flashIdx >= reviewableForRetry.length - 1" @click="flashIdx++; flashRevealed = false">Next</button>
              </div>
              <div class="d-flex gap-2">
                <button type="button" class="btn btn-outline-warning btn-sm ef-touch-target" @click="markFlashStatus('Revised')">Still hard</button>
                <button type="button" class="btn btn-ef-primary btn-sm ef-touch-target" @click="markFlashStatus('Mastered')">Got it</button>
              </div>
            </div>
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
    const detail = ref(null);
    const errorMetaByQid = ref({});
    const activeTab = ref("Mistakes");
    const searchText = ref("");
    const expandedIds = reactive({});
    const listRef = ref(null);

    const flashOpen = ref(false);
    const flashIdx = ref(0);
    const flashRevealed = ref(false);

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

    function itemGroup(item) {
      const q = item?.question;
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

    const allItems = computed(() => {
      const qs = detail.value?.questions || [];
      const ex = detail.value?.exam || {};
      const att = detail.value?.attempt || {};
      return qs.map((q) => {
        const r = q.response || {};
        const meta = errorMetaByQid.value[q.id] || {};
        const hasAttempt = Boolean(
          (r.chosen_option && String(r.chosen_option).trim())
          || (r.answer_text && String(r.answer_text).trim())
          || (Array.isArray(r.answer_attachments) && r.answer_attachments.length)
        );
        const isSkipped = !hasAttempt;
        const isWrong = hasAttempt && r.is_correct === false;
        return {
          id: meta.id || null,
          question_id: q.id,
          attempt_id: att.id,
          exam_id: ex.id,
          exam_title: ex.title,
          exam_type: ex.type,
          response_id: r.id || null,
          chosen_option: r.chosen_option || null,
          answer_text: r.answer_text || null,
          is_correct: r.is_correct,
          is_starred: Boolean(q.starred),
          is_wrong: isWrong,
          is_skipped: isSkipped,
          reason_tag: meta.reason_tag || "",
          status: meta.status || "Unresolved",
          note: meta.note !== undefined ? meta.note : (q.note || ""),
          question: q,
        };
      });
    });

    const mistakeItems = computed(() => allItems.value.filter((it) => it.is_wrong));
    const starredItems = computed(() => allItems.value.filter((it) => it.is_starred));
    const skippedItems = computed(() => allItems.value.filter((it) => it.is_skipped));

    const reviewableForRetry = computed(() => {
      const base = allItems.value.filter((it) => (it.is_wrong || it.is_starred) && !it.is_skipped);
      const nonMastered = base.filter((it) => it.status !== "Mastered");
      return nonMastered.length > 0 ? nonMastered : base;
    });

    const tabs = computed(() => [
      { id: "Mistakes", count: mistakeItems.value.length },
      { id: "Starred", count: starredItems.value.length },
      { id: "Skipped", count: skippedItems.value.length },
      { id: "All", count: allItems.value.length },
    ]);

    const filteredItems = computed(() => {
      let base = allItems.value;
      if (activeTab.value === "Mistakes") base = mistakeItems.value;
      else if (activeTab.value === "Starred") base = starredItems.value;
      else if (activeTab.value === "Skipped") base = skippedItems.value;
      const q = searchText.value.trim().toLowerCase();
      if (!q) return base;
      return base.filter((it) => {
        const qObj = it.question || {};
        const opts = qObj.options ? Object.values(qObj.options).join(" ") : "";
        return `${qObj.number} ${qObj.subject || ""} ${qObj.topic || ""} ${qObj.text || ""} ${opts} ${qObj.explanation || ""} ${it.note || ""}`.toLowerCase().includes(q);
      });
    });

    const activeFlashErr = computed(() => {
      if (!reviewableForRetry.value.length) return null;
      return reviewableForRetry.value[flashIdx.value % reviewableForRetry.value.length];
    });

    function itemKey(item) {
      return item?.id ? String(item.id) : `att-${currentAttemptId.value}-q-${item.question_id}`;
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
        const [det, errRes] = await Promise.all([
          api.get(`/api/attempts/${aid}`),
          api.get(`/api/errors?attempt_id=${aid}`).catch(() => ({ errors: [] })),
        ]);
        detail.value = det;
        const map = {};
        for (const e of errRes.errors || []) {
          if (e.question_id) map[e.question_id] = e;
        }
        errorMetaByQid.value = map;
        if (route.query.tab) {
          const hit = ["Mistakes", "Starred", "Skipped", "All"].find((t) => t.toLowerCase() === String(route.query.tab).toLowerCase());
          if (hit) activeTab.value = hit;
        } else if (mistakeItems.value.length === 0 && starredItems.value.length > 0) {
          activeTab.value = "Starred";
        }
        await nextTick();
      } catch (err) {
        detail.value = null;
        loadError.value = err?.message || "Attempt could not be loaded.";
      } finally {
        loading.value = false;
      }
    }

    async function updateEntry(item) {
      try {
        if (item.id) {
          await api.patch(`/api/errors/${item.id}`, {
            reason_tag: item.reason_tag,
            status: item.status,
            note: item.note,
          });
        } else if (item.question_id) {
          const res = await api.patch(`/api/errors/question/${item.question_id}`, {
            reason_tag: item.reason_tag,
            status: item.status,
            note: item.note,
          });
          if (res?.error_entry?.id) item.id = res.error_entry.id;
        }
        store.toast("Mistake note saved.", "success");
      } catch (e) {
        store.toast(e.message, "error");
      }
    }

    async function overrideErrorGrade(item, nextVal) {
      if (!item?.response_id || !item?.attempt_id) return;
      try {
        await api.post(`/api/attempts/${item.attempt_id}/responses/${item.response_id}/override`, {
          override_correct: nextVal,
        });
        store.toast("Marked correct & updated score!", "success");
        await loadData();
      } catch (e) {
        store.toast(e.message, "error");
      }
    }

    async function acceptErrorAlternative(item) {
      const q = item?.question;
      const ans = item?.chosen_option || item?.answer_text;
      if (!q?.id || !ans) return;
      try {
        const parts = String(ans).split(/\s*;;\s*/);
        const totalBlanks = Math.max(1, Number(q.blank_count || 1));
        for (let idx = 0; idx < totalBlanks; idx++) {
          const val = (parts[idx] || "").trim();
          if (val) {
            await api.post(`/api/questions/${q.id}/accept-alternative`, { blank_index: idx, answer: val });
          }
        }
        store.toast("Added to accepted alternatives & re-scored!", "success");
        await loadData();
      } catch (e) {
        store.toast(e.message, "error");
      }
    }

    async function startRetryExam() {
      const qIds = reviewableForRetry.value.map((x) => x.question_id).filter(Boolean);
      const eIds = reviewableForRetry.value.map((x) => x.id).filter(Boolean);
      if (!qIds.length && !eIds.length) return;
      try {
        const res = await api.post("/api/errors/retry", { error_ids: eIds, question_ids: qIds });
        router.push(`/exam/${res.attempt_id}`);
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    function startFlashReview() {
      if (!reviewableForRetry.value.length) return;
      flashIdx.value = 0;
      flashRevealed.value = false;
      flashOpen.value = true;
    }

    async function markFlashStatus(st) {
      const item = activeFlashErr.value;
      if (!item) return;
      item.status = st;
      await updateEntry(item);
      if (flashIdx.value < reviewableForRetry.value.length - 1) {
        flashIdx.value += 1;
        flashRevealed.value = false;
      } else {
        flashOpen.value = false;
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
        router.push("/errors");
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    onMounted(loadData);
    watch(() => route.params.attemptId, () => loadData());

    return {
      loading,
      loadError,
      detail,
      localDateStr,
      localDateLabel,
      activeTab,
      tabs,
      searchText,
      filteredItems,
      mistakeItems,
      starredItems,
      skippedItems,
      reviewableForRetry,
      expandedIds,
      listRef,
      itemKey,
      itemGroup,
      updateEntry,
      overrideErrorGrade,
      acceptErrorAlternative,
      startRetryExam,
      startFlashReview,
      flashOpen,
      flashIdx,
      flashRevealed,
      activeFlashErr,
      markFlashStatus,
      removeCurrentExam,
    };
  },
};
if (typeof window !== "undefined") window.ErrorAttemptView = ErrorAttemptView;

