/* Reusable unchanged question/answer/solution card for #/solutions/:attemptId */

const EfSolutionQuestionCard = {
  props: {
    q: { type: Object, required: true },
    examId: { type: Number, default: null },
    examTitle: { type: String, default: "" },
    examMarksCorrect: { type: Number, default: 4 },
    attemptStatus: { type: String, default: "submitted" },
    group: { type: Object, default: null },
    selfDraft: { type: Array, default: () => [0] },
  },
  emits: [
    "toggle-star",
    "save-note",
    "override-grade",
    "accept-alternative",
    "set-self-score",
    "save-self-review",
  ],
  template: `
    <div class="ef-card">
      <div class="d-flex justify-content-between align-items-center mb-2">
        <div class="d-flex flex-wrap align-items-center gap-2">
          <span class="badge ef-badge-accent">Q{{ q.number }}</span>
          <span
            v-if="q.source_number && q.source_number !== q.number"
            class="badge bg-body-secondary text-body border"
          >printed as Q{{ q.source_number }}</span>
          <span v-if="q.source || q.year" class="badge bg-body-secondary text-body border">{{ q.source || q.year }}</span>
          <span class="badge" :class="statusChipClass(q)">{{ statusLabel(q) }}</span>
          <span v-if="!hasQuestionKey(q)" class="badge ef-badge-warn">no key</span>
          <span v-else-if="q.key_may_not_be_scoreable" class="badge ef-badge-warn">key may not be scoreable</span>
          <span v-if="q.answer_source === 'pdf_unverified'" class="badge ef-badge-info">from PDF, unverified</span>
          <span
            v-if="q.low_confidence"
            class="badge ef-badge-warn"
            :title="(q.parse_warnings && q.parse_warnings.length) ? q.parse_warnings.join('; ') : 'Parsed with low confidence during import'"
          ><i class="bi bi-exclamation-triangle-fill me-1" aria-hidden="true"></i>Low Confidence</span>
          <span class="small text-muted"><i class="bi bi-clock me-1"></i>{{ q.response?.time_spent_sec || 0 }}s</span>
        </div>
        <button class="btn btn-sm btn-link p-0 text-decoration-none" @click="$emit('toggle-star', q)" title="Star question">
          <i class="bi fs-5" :class="q.starred ? 'bi-star-fill text-warning' : 'bi-star text-muted'"></i>
        </button>
      </div>

      <div v-if="group" class="p-2 mb-3 rounded border bg-body-tertiary small">
        <strong class="d-block text-muted mb-1">{{ group.title || 'Shared Context' }}</strong>
        <ef-rich
          :content="group.content"
          :content-format="group.content_format || 'md'"
          :question-id="'sol-grp-' + group.id"
          scope="group"
          :figures="group.figures || []"
          :exam-id="q.exam_id"
          :exam-title="examTitle"
        />
      </div>

      <div class="mb-3 fw-medium">
        <ef-rich
          :content="q.text"
          :content-format="q.content_format || 'plain'"
          :question-id="q.id"
          scope="stem"
          :figures="q.figures || []"
          :exam-id="q.exam_id"
          :exam-title="examTitle"
        />
      </div>
      <div v-if="q.image_path" class="mb-3">
        <ef-asset
          :asset-key="q.image_asset_key || ''"
          :src="'/uploads/' + q.image_path"
          :sha256="q.image_sha256 || ''"
          :storage="q.image_storage || 'server'"
          :exam-id="q.exam_id"
          :exam-title="examTitle"
          :question-id="q.id"
          alt="Question diagram"
          img-class="img-fluid rounded border"
          img-style="max-height: 220px;"
        />
      </div>

      <div class="row g-2 mb-3" v-if="questionOptionKeys(q).length > 0">
        <div class="col-md-6" v-for="opt in questionOptionKeys(q)" :key="opt">
          <div class="p-2 rounded border small d-flex align-items-start gap-2" :class="optionHighlight(q, opt)">
            <strong>{{ opt }})</strong>
            <div class="flex-grow-1">
              <ef-rich
                :content="q.options[opt]"
                :content-format="q.content_format || 'plain'"
                :question-id="q.id + '-sol-opt-' + opt"
                scope="option"
                :figures="q.figures || []"
                :exam-id="q.exam_id"
                :exam-title="examTitle"
              />
            </div>
          </div>
        </div>
      </div>
      <div v-else-if="isWrittenQ(q)" class="p-3 rounded border mb-3 small">
        <div class="mb-3">
          <div class="fw-semibold text-muted mb-1">Your Written Answer</div>
          <div v-if="(q.response?.answer_text || '').trim()" class="p-2 rounded bg-body-tertiary border">
            <ef-rich :content="q.response.answer_text" content-format="md" :question-id="q.id + '-ans'" scope="written" />
          </div>
          <div v-else class="text-muted fst-italic">No written response submitted.</div>
          <div v-if="q.response?.answer_attachments?.length" class="d-flex flex-wrap gap-2 mt-2">
            <ef-asset
              v-for="(att, aIdx) in q.response.answer_attachments"
              :key="att.asset_key || aIdx"
              :asset-key="att.asset_key"
              :src="att.url || ('/api/assets/' + encodeURIComponent(att.asset_key) + '/file')"
              :exam-id="q.exam_id"
              :exam-title="examTitle"
              :question-id="q.id"
              :alt="'Attached written work ' + (aIdx + 1)"
              img-class="rounded border"
              img-style="max-height: 110px;"
            />
          </div>
        </div>

        <div v-if="q.model_answer" class="mb-3">
          <div class="fw-semibold text-success-emphasis mb-1">Model Answer</div>
          <div class="p-2 rounded bg-body-tertiary border">
            <ef-rich :content="q.model_answer" content-format="md" :question-id="q.id + '-model'" scope="model_answer" :figures="q.figures || []" />
          </div>
        </div>

        <div v-if="q.response?.id" class="p-2 rounded bg-body-tertiary border">
          <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2">
            <span class="fw-semibold">
              Self-Review Rubric
              <span class="badge ms-1" :class="q.response.review_status === 'done' ? 'text-bg-success' : 'text-bg-warning'">
                {{ q.response.review_status === 'done' ? 'Reviewed' : 'Pending Review' }}
              </span>
            </span>
            <span class="ef-mono fw-semibold">Awarded: {{ rubricTotal() }} / {{ rubricMax() }}</span>
          </div>
          <div v-for="(item, rIdx) in (q.rubric || [])" :key="rIdx" class="border rounded p-2 mb-2 bg-body">
            <div class="d-flex justify-content-between align-items-start gap-2 flex-wrap">
              <div class="flex-grow-1">
                <div>{{ item.text }} <span class="text-muted">({{ item.marks }} marks)</span></div>
                <div v-if="q.response?.rubric_hints && q.response.rubric_hints[rIdx]" class="d-flex flex-wrap gap-1 mt-1">
                  <span v-for="kw in q.response.rubric_hints[rIdx].matched_keywords" :key="'m-' + kw" class="badge text-bg-success">+ {{ kw }}</span>
                  <span v-for="kw in q.response.rubric_hints[rIdx].missing_keywords" :key="'x-' + kw" class="badge bg-secondary-subtle text-body border">missing: {{ kw }}</span>
                </div>
              </div>
              <div class="input-group input-group-sm" style="width: 130px;">
                <span class="input-group-text">Marks</span>
                <input
                  type="number"
                  step="0.5"
                  min="0"
                  :max="item.marks"
                  class="form-control"
                  :aria-label="'Rubric criterion ' + (rIdx + 1) + ' score for Q' + q.number"
                  :value="selfDraft[rIdx] ?? 0"
                  @input="$emit('set-self-score', q, rIdx, $event.target.value, item.marks)"
                />
              </div>
            </div>
          </div>
          <div v-if="!q.rubric || !q.rubric.length" class="mb-2">
            <label class="form-label small mb-1" :for="'selfSingle-' + q.id">Manual Marks (out of {{ q.marks_correct ?? examMarksCorrect }})</label>
            <input
              :id="'selfSingle-' + q.id"
              type="number"
              step="0.5"
              min="0"
              :max="q.marks_correct ?? examMarksCorrect"
              class="form-control form-control-sm"
              style="max-width: 140px;"
              :value="selfDraft[0] ?? 0"
              @input="$emit('set-self-score', q, 0, $event.target.value, q.marks_correct ?? examMarksCorrect)"
            />
          </div>
          <button type="button" class="btn btn-ef-primary btn-sm" @click="$emit('save-self-review', q)">
            <i class="bi bi-check2-square me-1" aria-hidden="true"></i>Save Self-Review
          </button>
        </div>
      </div>
      <div v-else-if="isTypedQ(q)" class="p-3 rounded border mb-3 small">
        <div class="d-flex flex-wrap gap-4 mb-1">
          <div>
            <span class="text-muted">Your answer:</span>
            <strong class="ms-1 ef-mono" :class="q.response?.is_correct === true ? 'text-success-emphasis' : (q.response?.is_correct === false ? 'text-danger-emphasis' : '')">
              {{ q.response?.chosen_option ? formatBlankAnswer(q.response.chosen_option) : 'Skipped' }}
            </strong>
          </div>
          <div>
            <span class="text-muted">Correct answer(s):</span>
            <strong class="ms-1 text-success-emphasis ef-mono">{{ formatAcceptedKey(q) }}</strong>
          </div>
        </div>
        <div v-if="q.response?.override_correct !== null && q.response?.override_correct !== undefined" class="text-info-emphasis small">
          <i class="bi bi-check2-circle me-1"></i>Manually overridden to {{ q.response.override_correct ? 'Correct' : 'Incorrect' }}
        </div>
      </div>

      <div class="d-flex flex-wrap gap-2 mb-3" v-if="q.response?.id && attemptStatus === 'submitted'">
        <button
          v-if="q.response.is_correct !== true"
          type="button"
          class="btn btn-outline-success btn-sm"
          @click="$emit('override-grade', q, true)"
        >Mark my answer correct</button>
        <button
          v-else
          type="button"
          class="btn btn-outline-danger btn-sm"
          @click="$emit('override-grade', q, false)"
        >Mark my answer incorrect</button>
        <button
          v-if="q.response.override_correct !== null && q.response.override_correct !== undefined"
          type="button"
          class="btn btn-outline-secondary btn-sm"
          @click="$emit('override-grade', q, null)"
        >Clear Override</button>
        <button
          v-if="canAcceptAlternative(q)"
          type="button"
          class="btn btn-outline-primary btn-sm"
          @click="$emit('accept-alternative', q)"
        >Add my answer as an accepted alternative</button>
      </div>

      <div v-if="q.explanation" class="p-3 rounded bg-body-tertiary border small mb-2">
        <div class="fw-semibold mb-1"><i class="bi bi-lightbulb me-1 text-warning"></i>Explanation</div>
        <ef-rich
          :content="q.explanation"
          :content-format="q.content_format || 'plain'"
          :question-id="q.id + '-exp'"
          scope="explanation"
          :figures="q.figures || []"
          :exam-id="q.exam_id"
          :exam-title="examTitle"
        />
      </div>
      <div v-else-if="q.page_image_path" class="mb-2">
        <small class="text-muted d-block mb-1">Solution page fallback:</small>
        <ef-asset
          :asset-key="q.page_asset_key || ''"
          :src="'/uploads/' + q.page_image_path"
          :sha256="q.page_sha256 || ''"
          :storage="q.page_storage || 'server'"
          :exam-id="q.exam_id"
          :exam-title="examTitle"
          :question-id="q.id"
          alt="Page fallback"
          img-class="img-fluid rounded border"
          img-style="max-height: 240px;"
        />
      </div>

      <!-- Personal Note -->
      <div class="input-group input-group-sm mt-2">
        <span class="input-group-text"><i class="bi bi-pencil"></i></span>
        <input
          type="text"
          class="form-control"
          placeholder="Add your personal study note..."
          v-model="q.note"
          @change="$emit('save-note', q)"
        />
      </div>
    </div>
  `,
  setup(props) {
    const OPTION_LETTERS = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"];
    const TYPED_QTYPES = new Set(["numerical", "tita", "fill_blank"]);
    const WRITTEN_QTYPES = new Set(["short_answer", "long_answer"]);

    function isTypedQ(q) {
      return Boolean(q && TYPED_QTYPES.has(q.question_type));
    }

    function isWrittenQ(q) {
      return Boolean(q && WRITTEN_QTYPES.has(q.question_type));
    }

    function hasQuestionKey(q) {
      return Boolean(q && (q.correct_option || (Array.isArray(q.accepted_answers) && q.accepted_answers.length) || WRITTEN_QTYPES.has(q.question_type)));
    }

    function statusLabel(q) {
      const r = q.response || {};
      if (WRITTEN_QTYPES.has(q.question_type)) {
        if (r.review_status === "done") return r.is_correct === true ? "Correct" : "Reviewed";
        return "Needs Review";
      }
      if (!hasQuestionKey(q) && r.override_correct == null) return "No Key";
      if (!r.chosen_option) return "Skipped";
      if (r.is_correct === true) return "Correct";
      if (r.is_correct === false) return "Wrong";
      return "Attempted";
    }

    function statusChipClass(q) {
      const lbl = statusLabel(q);
      if (lbl === "Correct" || lbl === "Reviewed") return "bg-success";
      if (lbl === "Needs Review") return "bg-warning text-dark";
      if (lbl === "Wrong") return "bg-danger";
      return "bg-secondary";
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

    function optionHighlight(q, opt) {
      const chosen = String(q.response?.chosen_option || "");
      const correct = String(q.correct_option || "");
      const chosenSet = q.question_type === "multiple_correct" ? chosen.split(",").map((s) => s.trim()) : [chosen];
      const correctSet = q.question_type === "multiple_correct" ? correct.split(",").map((s) => s.trim()) : [correct];
      if (correct && correctSet.includes(opt)) return "border-success bg-success-subtle";
      if (chosen && chosenSet.includes(opt) && correct && !correctSet.includes(opt)) return "border-danger bg-danger-subtle";
      return "";
    }

    function formatBlankAnswer(raw) {
      if (!raw) return "";
      const parts = String(raw).split(/\s*;;\s*/);
      if (parts.length <= 1) return String(raw);
      return parts.map((p, idx) => `Blank ${idx + 1}: ${p || "—"}`).join(" | ");
    }

    function formatAcceptedKey(q) {
      if (!q) return "—";
      const acc = Array.isArray(q.accepted_answers) && q.accepted_answers.length ? q.accepted_answers : null;
      let base = "";
      if (acc) {
        if (acc.length === 1) {
          base = acc[0].join(" | ");
        } else {
          base = acc.map((grp, idx) => `Blank ${idx + 1}: ${grp.join(" | ")}`).join(" ;; ");
        }
      } else {
        base = q.correct_option || "";
      }
      if (!base) return "—";
      if (q.abs_tol && Number(q.abs_tol) > 0 && !base.includes("±")) {
        base += ` (±${q.abs_tol})`;
      }
      return base;
    }

    function canAcceptAlternative(q) {
      return Boolean(isTypedQ(q) && q?.response?.chosen_option && q?.response?.is_correct !== true);
    }

    function rubricTotal() {
      return (props.selfDraft || []).reduce((s, x) => s + Number(x || 0), 0);
    }

    function rubricMax() {
      const rb = props.q?.rubric || [];
      if (rb.length) return rb.reduce((s, item) => s + Number(item.marks || 0), 0);
      return Number(props.q?.marks_correct ?? props.examMarksCorrect ?? 0);
    }

    return {
      isTypedQ,
      isWrittenQ,
      hasQuestionKey,
      statusLabel,
      statusChipClass,
      questionOptionKeys,
      optionHighlight,
      formatBlankAnswer,
      formatAcceptedKey,
      canAcceptAlternative,
      rubricTotal,
      rubricMax,
    };
  },
};
if (typeof window !== "undefined") window.EfSolutionQuestionCard = EfSolutionQuestionCard;

