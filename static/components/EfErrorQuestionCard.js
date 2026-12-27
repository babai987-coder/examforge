/* Reusable unchanged mistake/starred/skipped question card for Error Analysis & #/errors/:attemptId */

const EfErrorQuestionCard = {
  props: {
    err: { type: Object, required: true },
    errKeyStr: { type: String, required: true },
    group: { type: Object, default: null },
    expanded: { type: Boolean, default: false },
    showReviewTools: { type: Boolean, default: true },
  },
  emits: [
    "toggle-expand",
    "update-entry",
    "override-grade",
    "accept-alternative",
  ],
  template: `
    <div
      class="ef-mistake-row p-3"
      :class="{ 'is-mastered': err.status === 'Mastered', 'is-revising': err.status === 'Revised' }"
    >
      <!-- Card Header Strip + Review Tools Toggle -->
      <div class="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-2">
        <div class="d-flex flex-wrap align-items-center gap-2">
          <strong>Q{{ err.question?.number }}.</strong>
          <span
            v-if="err.question?.source_number && err.question.source_number !== err.question.number"
            class="badge bg-body-secondary text-body border"
          >printed as Q{{ err.question.source_number }}</span>
          <span
            v-if="err.question?.source || err.question?.year"
            class="badge bg-body-secondary text-body border"
          >{{ err.question.source || err.question.year }}</span>
          <span v-if="err.is_starred || err.question?.starred" class="ef-chip ef-tone-warning">
            <i class="bi bi-star-fill me-1" aria-hidden="true"></i>Starred
          </span>
          <span v-if="err.question?.topic_path || err.question?.topic" class="ef-filter-chip">
            {{ err.question?.topic_path || err.question?.topic }}
          </span>
          <span v-if="err.reason_tag" class="ef-chip ef-tone-warning">{{ err.reason_tag }}</span>
          <span v-if="showReviewTools" class="ef-chip" :class="statusToneClass(err.status)">{{ statusDisplay(err.status) }}</span>
          <span
            v-if="err.question?.low_confidence"
            class="badge ef-badge-warn"
            :title="(err.question?.parse_warnings && err.question.parse_warnings.length) ? err.question.parse_warnings.join('; ') : 'Parsed with low confidence during import'"
          ><i class="bi bi-exclamation-triangle-fill me-1" aria-hidden="true"></i>Low Confidence</span>
        </div>
        <button
          v-if="showReviewTools"
          type="button"
          class="btn btn-outline-secondary btn-sm ef-touch-target ef-err-expand-btn no-print"
          :aria-expanded="expanded ? 'true' : 'false'"
          @click="$emit('toggle-expand', errKeyStr)"
        >
          <i class="bi me-1" :class="expanded ? 'bi-chevron-up' : 'bi-sliders'" aria-hidden="true"></i>
          <span>{{ expanded ? 'Hide tools' : 'Review tools' }}</span>
        </button>
      </div>

      <!-- Shared Context / Paragraph / DI Dataset / Graph -->
      <div v-if="group" class="mb-3 ef-err-context-box" data-testid="error-shared-context">
        <div class="fw-semibold small text-uppercase text-muted mb-1">
          {{ group.title || 'Shared Context / Paragraph / Dataset' }}
        </div>
        <ef-rich
          :content="group.content || ''"
          :content-format="group.content_format || 'md'"
          :question-id="'err-grp-' + errKeyStr + '-' + (group.group_id || group.id)"
          scope="group"
          :figures="group.figures || []"
        />
      </div>

      <!-- Question Stem (always visible directly) -->
      <div class="mb-3">
        <ef-rich
          :content="err.question?.text || ''"
          :content-format="err.question?.content_format || 'plain'"
          :question-id="'err-' + errKeyStr"
          scope="stem"
          :figures="err.question?.figures || []"
        />
        <div v-if="err.question?.image_path && !(err.question?.text || '').includes('fig:')" class="mt-2 text-center">
          <img :src="'/uploads/' + err.question.image_path" class="img-fluid rounded border" style="max-height: 360px;" alt="Question diagram" />
        </div>
      </div>

      <!-- Options (always visible directly) -->
      <div class="row g-2 mb-3" v-if="questionOptionKeys(err.question).length > 0">
        <div class="col-md-6" v-for="opt in questionOptionKeys(err.question)" :key="opt">
          <div class="p-2 rounded border small d-flex align-items-start gap-2" :class="errorOptionClass(err, opt)">
            <strong>{{ opt }})</strong>
            <div class="flex-grow-1">
              <ef-rich
                :content="err.question.options[opt]"
                :content-format="err.question?.content_format || 'plain'"
                :question-id="'err-' + errKeyStr + '-opt-' + opt"
                scope="option"
                :figures="err.question?.figures || []"
              />
            </div>
          </div>
        </div>
      </div>

      <!-- Wrong vs Correct Summary Pills -->
      <div class="d-flex flex-wrap gap-2 small mb-3">
        <span
          v-if="err.chosen_option || err.answer_text"
          class="ef-chip ef-mono"
          :class="err.is_correct === true ? 'ef-tone-success' : 'ef-tone-danger'"
        >
          <i class="bi me-1" :class="err.is_correct === true ? 'bi-check-circle' : 'bi-x-circle'" aria-hidden="true"></i>Your answer: {{ err.chosen_option || err.answer_text }}
        </span>
        <span v-else class="ef-chip ef-tone-neutral ef-mono">Skipped</span>
        <span class="ef-chip ef-tone-success ef-mono">
          <i class="bi bi-check-circle me-1" aria-hidden="true"></i>Correct: {{ formatAcceptedErr(err) }}
        </span>
      </div>

      <!-- Model Answer & Explanation (always visible directly) -->
      <div v-if="err.question?.model_answer" class="p-3 rounded bg-body-tertiary border small mb-2">
        <div class="fw-semibold mb-1">Model Answer</div>
        <ef-rich
          :content="err.question.model_answer"
          content-format="md"
          :question-id="'err-' + errKeyStr + '-model'"
          scope="model_answer"
          :figures="err.question?.figures || []"
        />
      </div>
      <div v-if="err.question?.explanation" class="p-3 rounded bg-body-tertiary border small mb-2">
        <div class="fw-semibold mb-1">Explanation</div>
        <ef-rich
          :content="err.question.explanation"
          :content-format="err.question?.content_format || 'plain'"
          :question-id="'err-' + errKeyStr + '-exp'"
          scope="explanation"
          :figures="err.question?.figures || []"
        />
      </div>

      <div v-if="err.note && !expanded" class="small ef-text-secondary mt-2">
        <strong>Note:</strong> {{ err.note }}
      </div>

      <!-- Collapsed Review Tools (Reason tags, Mastery status, Takeaway note, Overrides) -->
      <div v-if="showReviewTools && expanded" class="mt-3 pt-3 border-top no-print">
        <!-- Override Buttons (only when an actual answer was given and marked not correct) -->
        <div class="d-flex flex-wrap gap-2 mb-3" v-if="err.response_id && err.attempt_id && (err.chosen_option || err.answer_text) && err.is_correct !== true">
          <button
            type="button"
            class="btn btn-outline-success btn-sm ef-touch-target"
            @click="$emit('override-grade', err, true)"
          >Mark my answer correct</button>
          <button
            v-if="isTypedErr(err) && (err.chosen_option || err.answer_text)"
            type="button"
            class="btn btn-outline-primary btn-sm ef-touch-target"
            @click="$emit('accept-alternative', err)"
          >Add my answer as an accepted alternative</button>
        </div>

        <!-- Reason Icon Chips + 3-Step Status Segmented Control -->
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-3 mb-3">
          <div>
            <div class="ef-text-secondary fw-semibold mb-1">Why did this happen?</div>
            <div class="d-flex flex-wrap gap-1" role="group" :aria-label="'Reason tag for Q' + (err.question?.number || '')">
              <button
                v-for="rt in reasonMeta"
                :key="rt.label"
                type="button"
                class="btn btn-sm ef-touch-target"
                :class="err.reason_tag === rt.label ? 'btn-ef-primary' : 'btn-outline-secondary'"
                :aria-pressed="err.reason_tag === rt.label ? 'true' : 'false'"
                @click="err.reason_tag = (err.reason_tag === rt.label ? '' : rt.label); $emit('update-entry', err)"
              >
                <i class="bi me-1" :class="rt.icon" aria-hidden="true"></i>{{ rt.label }}
              </button>
            </div>
          </div>
          <div>
            <div class="ef-text-secondary fw-semibold mb-1">Mastery status</div>
            <ef-segmented
              :options="statusSteps"
              :model-value="err.status"
              :aria-label="'Mastery status for Q' + (err.question?.number || '')"
              @update:modelValue="(st) => { err.status = st; $emit('update-entry', err); }"
            />
          </div>
        </div>

        <!-- 1-Line Expanding Takeaway Note -->
        <div>
          <label :for="'errNote-' + errKeyStr" class="visually-hidden">Write takeaway or mistake note</label>
          <textarea
            :id="'errNote-' + errKeyStr"
            rows="1"
            class="form-control ef-touch-target"
            style="resize: vertical;"
            placeholder="Add a takeaway (what to remember next time)..."
            v-model="err.note"
            @focus="$event.target.rows = 3"
            @change="$emit('update-entry', err)"
          ></textarea>
        </div>
      </div>
      <div v-if="err.note" class="d-none d-print-block small mt-1">
        <strong>Note:</strong> {{ err.note }}
      </div>
    </div>
  `,
  setup() {
    const OPTION_LETTERS = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"];
    const TYPED_QTYPES = new Set(["numerical", "tita", "fill_blank"]);
    const reasonMeta = [
      { label: "Concept gap", icon: "bi-book" },
      { label: "Silly mistake", icon: "bi-lightning" },
      { label: "Calculation error", icon: "bi-calculator" },
      { label: "Time pressure", icon: "bi-stopwatch" },
      { label: "Guess", icon: "bi-dice-3" },
    ];
    const statusSteps = [
      { id: "Unresolved", label: "To practice" },
      { id: "Revised", label: "Revising" },
      { id: "Mastered", label: "Mastered" },
    ];

    function statusDisplay(st) {
      if (st === "Revised") return "Revising";
      if (!st || st === "Unresolved") return "To practice";
      return st;
    }

    function statusToneClass(st) {
      if (st === "Mastered") return "ef-tone-success";
      if (st === "Revised") return "ef-tone-warning";
      return "ef-tone-danger";
    }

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

    return {
      reasonMeta,
      statusSteps,
      statusDisplay,
      statusToneClass,
      isTypedErr,
      formatAcceptedErr,
      questionOptionKeys,
      errorOptionClass,
    };
  },
};
if (typeof window !== "undefined") window.EfErrorQuestionCard = EfErrorQuestionCard;

