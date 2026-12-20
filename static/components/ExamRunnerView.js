/* Section 2b: Exam Runner (Server-Authoritative Timer + Dual Offline Autosave) */

const ExamRunnerView = {
  template: `
    <div v-if="loading" class="p-4">
      <ef-skeleton :lines="5" height="24px" />
    </div>

    <div v-else-if="attempt && exam">
      <!-- Sticky Exam Topbar -->
      <div class="ef-exam-topbar d-flex flex-wrap justify-content-between align-items-center gap-2">
        <div class="d-flex align-items-center gap-3">
          <button class="btn btn-sm ef-icon-btn" @click="$router.push('/take-test')" title="Exit (progress is autosaved)">
            <i class="bi bi-arrow-left"></i>
          </button>
          <div>
            <h1 class="h6 fw-bold mb-0">{{ exam.title }}</h1>
            <div class="small" style="color: #cbd5e1;">
              Q {{ currentIdx + 1 }} of {{ questions.length }}
              <span v-if="tabSwitches > 0" class="ms-2 text-warning">
                <i class="bi bi-exclamation-triangle me-1"></i>Tab switches: {{ tabSwitches }}
              </span>
            </div>
          </div>
        </div>

        <div class="d-flex align-items-center gap-3">
          <div class="position-relative d-inline-block">
            <button
              type="button"
              class="btn btn-sm ef-icon-btn ef-touch-target"
              aria-label="How this test runner works"
              title="How this test runner works"
              :aria-expanded="runnerHelpOpen ? 'true' : 'false'"
              @click="runnerHelpOpen = !runnerHelpOpen"
            ><i class="bi bi-question-circle" aria-hidden="true"></i></button>
            <div v-if="runnerHelpOpen" class="ef-popover-card shadow-sm p-3 text-body" style="right: 0; left: auto;" role="status">
              <div class="d-flex justify-content-between align-items-start gap-2">
                <p class="small mb-0">Answers autosave every few seconds locally and on the server. Use N for next, M to mark, and the question palette to jump anytime.</p>
                <button type="button" class="btn-close" aria-label="Close runner help" @click="runnerHelpOpen = false"></button>
              </div>
            </div>
          </div>
          <span class="badge" :class="syncStatus === 'Saved' ? 'bg-success-subtle text-success' : 'bg-warning text-dark'">
            <i class="bi" :class="syncStatus === 'Saved' ? 'bi-cloud-check' : 'bi-wifi-off'"></i>
            {{ syncStatus }}
          </span>
          <div class="ef-timer-pill" :class="timerStateClass" aria-live="off">
            <i class="bi bi-clock me-2"></i>{{ formattedTimer }}
          </div>
          <button
            type="button"
            id="submitTestBtn"
            class="btn btn-sm fw-semibold"
            :class="submitLocked ? 'btn-secondary' : (submitPulse ? 'btn-success ef-submit-pulse' : 'btn-success')"
            :disabled="submitLocked || submitting"
            :aria-disabled="(submitLocked || submitting) ? 'true' : 'false'"
            @click="openSubmitConfirm"
          >{{ submitButtonLabel }}</button>
          <button class="btn btn-sm ef-icon-btn d-none d-md-inline-flex" @click="toggleFullscreen" title="Toggle Fullscreen">
            <i class="bi" :class="isFullscreen ? 'bi-fullscreen-exit' : 'bi-fullscreen'"></i>
          </button>
        </div>
      </div>

      <!-- Main Exam Body -->
      <div class="container-fluid py-4 px-3 px-lg-4">
        <div class="row g-4">
          <div class="col-lg-8">
            <div class="ef-card" v-if="currentQ" ref="questionCardRef">
              <div class="d-flex justify-content-between align-items-center mb-3 pb-2 border-bottom">
                <div class="d-flex flex-wrap align-items-center gap-2">
                  <span class="badge ef-badge-accent fs-6">Question {{ currentQ.number }}</span>
                  <span
                    v-if="currentQ.source_number && currentQ.source_number !== currentQ.number"
                    class="badge bg-body-secondary text-body border"
                  >printed as Q{{ currentQ.source_number }}</span>
                  <span class="badge bg-secondary-subtle text-body">{{ currentQ.subject }} · {{ currentQ.topic }}</span>
                  <span v-if="currentQ.source || currentQ.year" class="badge bg-body-secondary text-body border">{{ currentQ.source || currentQ.year }}</span>
                  <span
                    v-if="currentQ.low_confidence"
                    class="badge ef-badge-warn"
                    aria-label="Parsed in low confidence"
                    :title="(currentQ.parse_warnings && currentQ.parse_warnings.length) ? currentQ.parse_warnings.join('; ') : 'Parsed with low confidence during import'"
                  ><i class="bi bi-exclamation-triangle-fill me-1" aria-hidden="true"></i>Low Confidence</span>
                </div>
                <div class="small text-muted">
                  {{ questionMarksText(currentQ) }}
                </div>
              </div>

              <div v-if="currentQ.low_confidence" class="p-2 px-3 rounded mb-3 small border d-flex align-items-start gap-2 ef-lowconf-note" role="note">
                <i class="bi bi-exclamation-triangle-fill mt-1 flex-shrink-0" aria-hidden="true"></i>
                <div>
                  <strong>Parsed in Low Confidence:</strong>
                  <span v-if="currentQ.parse_warnings && currentQ.parse_warnings.length">{{ currentQ.parse_warnings.join(' · ') }}</span>
                  <span v-else>Kept as-is from source PDF; verify question and options carefully.</span>
                </div>
              </div>

              <div v-if="currentGroup" class="p-3 mb-3 rounded border bg-body-tertiary">
                <div class="small fw-semibold text-muted mb-1">
                  <i class="bi bi-layers me-1" aria-hidden="true"></i>{{ currentGroup.title || 'Shared Context' }}
                </div>
                <ef-rich
                  :content="currentGroup.content"
                  :content-format="currentGroup.content_format || 'md'"
                  :question-id="'grp-' + currentGroup.id"
                  scope="group"
                  :figures="currentGroup.figures || []"
                  :exam-id="exam.id"
                  :exam-title="exam.title"
                />
              </div>

              <div class="fs-5 mb-4 lh-base">
                <ef-rich
                  :content="currentQ.text"
                  :content-format="currentQ.content_format || 'plain'"
                  :question-id="currentQ.id"
                  scope="stem"
                  :figures="currentQ.figures || []"
                  :exam-id="exam.id"
                  :exam-title="exam.title"
                />
              </div>

              <div v-if="currentQ.image_path" class="mb-4 text-center">
                <div class="d-block" @click="cropZoomOpen = true" style="cursor: zoom-in;">
                  <ef-asset
                    :asset-key="currentQ.image_asset_key || ''"
                    :src="'/uploads/' + currentQ.image_path"
                    :sha256="currentQ.image_sha256 || ''"
                    :storage="currentQ.image_storage || 'server'"
                    :exam-id="currentQ.exam_id"
                    :exam-title="exam.title"
                    :question-id="currentQ.id"
                    alt="Question diagram or source crop"
                    img-class="img-fluid rounded border w-100"
                    :img-style="currentQ.low_confidence ? 'width: 100%; max-height: 440px; object-fit: contain;' : 'max-height: 320px;'"
                  />
                </div>
                <button
                  type="button"
                  class="btn btn-outline-secondary btn-sm mt-2"
                  @click="cropZoomOpen = true"
                >
                  <i class="bi bi-zoom-in me-1" aria-hidden="true"></i>Click image to zoom
                </button>
              </div>

              <!-- Typed Input (TITA / Fill in the Blank) -->
              <div v-if="isCurrentTyped" :key="'typed-' + currentQ.id" class="mb-4">
                <div class="d-flex flex-column gap-3" style="max-width: 420px;">
                  <div v-for="bIdx in blankIndices" :key="currentQ.id + '-b-' + bIdx">
                    <label :for="'typedBlank-' + currentQ.id + '-' + bIdx" class="form-label fw-semibold small mb-1">
                      Blank {{ bIdx + 1 }}<span v-if="currentQ.answer_kind === 'number'" class="text-muted fw-normal ms-1">(Numeric)</span>
                    </label>
                    <input
                      :id="'typedBlank-' + currentQ.id + '-' + bIdx"
                      type="text"
                      class="form-control form-control-lg ef-mono"
                      :inputmode="currentQ.answer_kind === 'number' ? 'decimal' : 'text'"
                      autocomplete="off"
                      autocapitalize="off"
                      spellcheck="false"
                      maxlength="500"
                      :value="getTypedBlankVal(currentQ, bIdx)"
                      @input="onTypedBlankInput(currentQ, bIdx, $event.target.value)"
                      @keydown.enter.prevent="flushTypedDebounce()"
                      :placeholder="currentQ.answer_kind === 'number' ? 'Enter number...' : 'Type answer...'"
                    />
                  </div>
                </div>
              </div>
              <!-- Written Answer Input (Short / Long Answer with Markdown & Photo Upload) -->
              <div v-else-if="isCurrentWritten" :key="'written-' + currentQ.id" class="mb-4">
                <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2">
                  <div class="btn-group btn-group-sm" role="group" aria-label="Written response mode">
                    <button type="button" class="btn" :class="!writtenPreview ? 'btn-primary' : 'btn-outline-secondary'" @click="writtenPreview = false">Write</button>
                    <button type="button" class="btn" :class="writtenPreview ? 'btn-primary' : 'btn-outline-secondary'" @click="writtenPreview = true">Preview</button>
                  </div>
                  <div class="small text-muted d-flex align-items-center gap-2">
                    <span :class="writtenWordClass">{{ writtenWordCount }} words</span>
                    <span v-if="currentQ.word_min || currentQ.word_max">
                      (target {{ currentQ.word_min || 0 }}–{{ currentQ.word_max || '∞' }})
                    </span>
                  </div>
                </div>
                <textarea
                  v-if="!writtenPreview"
                  :id="'writtenBox-' + currentQ.id"
                  class="form-control font-monospace"
                  :rows="currentQ.question_type === 'long_answer' ? 8 : 4"
                  maxlength="20000"
                  :aria-label="'Written answer for question ' + currentQ.number"
                  :value="currentResp?.answer_text || ''"
                  @input="onWrittenInput(currentQ, $event.target.value)"
                  @keydown="onWrittenKeydown($event, currentQ)"
                  placeholder="Write your explanation here (Markdown & LaTeX $...$ supported, Tab inserts spaces)..."
                ></textarea>
                <div v-else class="p-3 rounded border bg-body-tertiary mb-2" style="min-height: 120px;">
                  <ef-rich
                    v-if="(currentResp?.answer_text || '').trim()"
                    :content="currentResp.answer_text"
                    content-format="md"
                    :question-id="currentQ.id + '-written-preview'"
                    scope="written"
                    :exam-id="exam.id"
                    :exam-title="exam.title"
                  />
                  <span v-else class="small text-muted">Nothing written yet.</span>
                </div>
                <div class="d-flex flex-wrap align-items-center gap-2 mt-2">
                  <input ref="attInputRef" type="file" accept="image/*" class="d-none" @change="onAttachmentSelected" />
                  <button
                    type="button"
                    class="btn btn-outline-secondary btn-sm"
                    :disabled="uploadingAttachment || (currentResp?.answer_attachments?.length || 0) >= 5"
                    @click="$refs.attInputRef.click()"
                  >
                    <i class="bi bi-camera me-1" aria-hidden="true"></i>{{ uploadingAttachment ? 'Uploading...' : 'Attach work photo' }}
                  </button>
                  <span class="small text-muted">{{ (currentResp?.answer_attachments?.length || 0) }}/5 photos</span>
                </div>
                <div v-if="currentResp?.answer_attachments?.length" class="d-flex flex-wrap gap-2 mt-2">
                  <div v-for="(att, aIdx) in currentResp.answer_attachments" :key="att.asset_key || aIdx" class="position-relative border rounded p-1 bg-body-tertiary">
                    <ef-asset
                      :asset-key="att.asset_key"
                      :src="att.url || ('/api/assets/' + encodeURIComponent(att.asset_key) + '/file')"
                      :exam-id="exam.id"
                      :exam-title="exam.title"
                      :question-id="currentQ.id"
                      :alt="'Written work photo ' + (aIdx + 1)"
                      img-class="rounded"
                      img-style="max-height: 84px; max-width: 120px; object-fit: cover;"
                    />
                    <button
                      type="button"
                      class="btn btn-danger btn-sm py-0 px-1 position-absolute top-0 end-0"
                      :aria-label="'Remove photo ' + (aIdx + 1)"
                      @click="removeAttachment(currentQ, aIdx)"
                    >&times;</button>
                  </div>
                </div>
              </div>

              <div v-else :key="'opts-' + currentQ.id" :class="displayedOptions.length >= 6 ? 'row g-3 mb-4 ef-options-grid-2col' : 'd-flex flex-column gap-3 mb-4'">
                <div v-if="displayedOptions.length === 0" class="p-3 rounded border small ef-lowconf-note">
                  No choice options were extracted for this low-confidence question.
                </div>
                <div v-for="item in displayedOptions" :key="item.canonicalKey" :class="displayedOptions.length >= 6 ? 'col-12 col-md-6' : ''">
                  <button
                    type="button"
                    class="ef-option-card h-100"
                    :data-canonical-key="item.canonicalKey"
                    :data-display-label="item.displayLabel"
                    :class="{ selected: isOptionSelected(item.canonicalKey) }"
                    :aria-pressed="isOptionSelected(item.canonicalKey)"
                    @click="selectOption(item.canonicalKey)"
                  >
                    <span class="ef-option-badge">{{ item.displayLabel }}</span>
                    <div class="pt-1 flex-grow-1 text-start">
                      <ef-rich
                        :content="item.text"
                        :content-format="currentQ.content_format || 'plain'"
                        :question-id="currentQ.id + '-opt-' + item.canonicalKey"
                        scope="option"
                        :figures="currentQ.figures || []"
                        :exam-id="exam.id"
                        :exam-title="exam.title"
                      />
                    </div>
                  </button>
                </div>
              </div>

              <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 pt-3 border-top">
                <div class="d-flex gap-2">
                  <button class="btn btn-outline-secondary btn-sm" @click="prevQuestion" :disabled="currentIdx === 0">
                    <i class="bi bi-chevron-left me-1"></i>Previous (P)
                  </button>
                  <button
                    class="btn btn-sm"
                    :class="currentResp.marked ? 'btn-warning' : 'btn-outline-warning'"
                    @click="toggleMark"
                  >
                    <i class="bi bi-bookmark-fill me-1"></i>{{ currentResp.marked ? 'Marked' : 'Mark for Review (M)' }}
                  </button>
                  <button class="btn btn-outline-danger btn-sm" @click="clearOption" :disabled="!canClearCurrent">
                    Clear (C)
                  </button>
                </div>
                <button class="btn btn-ef-primary btn-sm" @click="nextQuestion" :disabled="currentIdx === questions.length - 1">
                  Save &amp; Next (N)<i class="bi bi-chevron-right ms-1"></i>
                </button>
              </div>
            </div>
          </div>

          <div class="col-lg-4">
            <div class="ef-card sticky-top" style="top: 84px;">
              <h2 class="h6 mb-3">Question Palette</h2>
              <div class="ef-palette-grid mb-3">
                <button
                  v-for="(q, idx) in questions"
                  :key="q.id"
                  type="button"
                  class="ef-q-btn"
                  :class="[responses[q.id]?.status || 'not_visited', { current: idx === currentIdx }]"
                  :aria-label="'Question ' + (idx + 1) + ', ' + paletteStateText(q.id) + (q.low_confidence ? ', low confidence' : '')"
                  :title="q.low_confidence ? 'Parsed in low confidence' : undefined"
                  @click="goTo(idx)"
                >
                  <span>{{ idx + 1 }}</span>
                  <i v-if="paletteIcon(q.id)" :class="paletteIcon(q.id)" style="font-size: 0.6rem; margin-left: 1px;" aria-hidden="true"></i>
                  <i v-if="q.low_confidence" class="bi bi-exclamation-triangle-fill ef-q-lowconf-icon" aria-hidden="true"></i>
                </button>
              </div>
              <div class="row g-2 small text-muted">
                <div class="col-6"><span class="badge bg-success me-1">&nbsp;</span>Answered ({{ counts.answered }})</div>
                <div class="col-6"><span class="badge bg-danger me-1">&nbsp;</span>Not Answered ({{ counts.not_answered }})</div>
                <div class="col-6"><span class="badge bg-warning me-1">&nbsp;</span>Marked ({{ counts.marked }})</div>
                <div class="col-6"><span class="badge bg-secondary me-1">&nbsp;</span>Not Visited ({{ counts.not_visited }})</div>
                <div class="col-12 mt-1" v-if="lowConfQuestionCount > 0">
                  <span class="badge ef-badge-warn me-1"><i class="bi bi-exclamation-triangle-fill" aria-hidden="true"></i></span>Low Confidence ({{ lowConfQuestionCount }})
                </div>
              </div>
              <div class="mt-3 pt-2 border-top small text-muted d-flex justify-content-between">
                <span>Auto-submits when timer ends</span>
                <span>{{ lastSavedLabel }}</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div id="submitUnlockLive" class="visually-hidden" aria-live="polite" aria-atomic="true">{{ submitLiveAnnouncement }}</div>
      <ef-modal :open="submitModalOpen" title="Submit Test?" @close="submitModalOpen = false">
        <p class="text-muted small mb-3">Review your response summary before finalizing. You cannot change answers after submitting.</p>
        <div class="row g-2 text-center mb-3">
          <div class="col-4">
            <div class="p-2 border rounded">
              <div class="fw-bold fs-5 text-success">{{ counts.answered + counts.answered_marked }}</div>
              <div class="small text-muted">Answered</div>
            </div>
          </div>
          <div class="col-4">
            <div class="p-2 border rounded">
              <div class="fw-bold fs-5 text-warning">{{ counts.marked + counts.answered_marked }}</div>
              <div class="small text-muted">Marked</div>
            </div>
          </div>
          <div class="col-4">
            <div class="p-2 border rounded">
              <div class="fw-bold fs-5 text-danger">{{ counts.not_answered + counts.not_visited }}</div>
              <div class="small text-muted">Unanswered</div>
            </div>
          </div>
        </div>
        <div class="d-flex justify-content-end gap-2">
          <button type="button" class="btn btn-outline-secondary" @click="submitModalOpen = false">Continue Test</button>
          <button type="button" id="confirmSubmitBtn" class="btn btn-success" :disabled="submitting || submitLocked" @click="confirmSubmitNow">
            {{ submitting ? 'Submitting...' : 'Confirm Submit' }}
          </button>
        </div>
      </ef-modal>

      <ef-modal :open="cropZoomOpen" :title="'Question ' + (currentQ?.number || '') + ' Zoom Preview'" @close="cropZoomOpen = false">
        <div v-if="currentQ && currentQ.image_path" class="text-center" style="max-height: 75vh; overflow: auto;">
          <ef-asset
            :asset-key="currentQ.image_asset_key || ''"
            :src="'/uploads/' + currentQ.image_path"
            :sha256="currentQ.image_sha256 || ''"
            :storage="currentQ.image_storage || 'server'"
            :exam-id="currentQ.exam_id"
            :exam-title="exam?.title || ''"
            :question-id="currentQ.id"
            alt="Zoomed question region"
            img-class="img-fluid rounded border"
            img-style="width: 100%; height: auto;"
          />
        </div>
      </ef-modal>
    </div>
  `,

  setup() {
    const { ref, reactive, computed, onMounted, onUnmounted, nextTick } = Vue;
    const route = VueRouter.useRoute();
    const router = VueRouter.useRouter();

    const loading = ref(true);
    const attempt = ref(null);
    const exam = ref(null);
    const questions = ref([]);
    const responses = reactive({});
    const currentIdx = ref(0);
    const remainingSec = ref(3600);
    const totalDurationSec = ref(3600);
    const elapsedSec = ref(0);
    const tabSwitches = ref(0);
    const submitModalOpen = ref(false);
    const cropZoomOpen = ref(false);
    const submitting = ref(false);
    const unlocksInSec = ref(0);
    const submitPulse = ref(false);
    const submitLiveAnnouncement = ref("");
    const isFullscreen = ref(false);
    const runnerHelpOpen = ref(false);
    const syncStatus = ref("Saved");
    const lastSavedLabel = ref("Synced");
    const questionCardRef = ref(null);

    let serverDeadlineMs = 0;
    let serverUnlockAtMs = 0;
    let wasSubmitLocked = false;
    let unlockToastShown = false;
    let pulseTimer = null;
    let tickTimer = null;
    let autosaveTimer = null;
    let resyncTimer = null;

    const OPTION_LETTERS = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"];
    const TYPED_QTYPES = new Set(["numerical", "tita", "fill_blank"]);
    const WRITTEN_QTYPES = new Set(["short_answer", "long_answer"]);
    const typedDrafts = reactive({});
    const groupsMap = reactive({});
    const writtenPreview = ref(false);
    const uploadingAttachment = ref(false);
    let typedDebounceTimer = null;
    let pendingTypedQid = null;

    const currentQ = computed(() => questions.value[currentIdx.value] || null);
    const currentGroup = computed(() => {
      const q = currentQ.value;
      if (!q) return null;
      if (q.group_id && groupsMap[q.group_id]) return groupsMap[q.group_id];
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
    });
    const lowConfQuestionCount = computed(() => questions.value.filter((q) => q.low_confidence).length);
    const currentResp = computed(() => (currentQ.value ? responses[currentQ.value.id] : {}));
    const isCurrentTyped = computed(() => Boolean(currentQ.value && TYPED_QTYPES.has(currentQ.value.question_type)));
    const isCurrentWritten = computed(() => Boolean(currentQ.value && WRITTEN_QTYPES.has(currentQ.value.question_type)));
    const writtenWordCount = computed(() => {
      const txt = String(currentResp.value?.answer_text || "").trim();
      return txt ? txt.split(/\s+/).length : 0;
    });
    const writtenWordClass = computed(() => {
      const q = currentQ.value;
      const cnt = writtenWordCount.value;
      if (!q) return "";
      if (q.word_max && cnt > q.word_max) return "text-warning-emphasis fw-semibold";
      if (q.word_min && cnt > 0 && cnt < q.word_min) return "text-info-emphasis fw-semibold";
      return "";
    });
    const blankIndices = computed(() => {
      const n = Math.max(1, Number(currentQ.value?.blank_count || 1));
      return Array.from({ length: n }, (_, i) => i);
    });
    const canClearCurrent = computed(() => {
      if (!currentQ.value) return false;
      if (currentResp.value?.chosen_option) return true;
      if (String(currentResp.value?.answer_text || "").trim()) return true;
      if (Array.isArray(currentResp.value?.answer_attachments) && currentResp.value.answer_attachments.length > 0) return true;
      const arr = typedDrafts[currentQ.value.id];
      return Array.isArray(arr) && arr.some((v) => String(v || "").length > 0);
    });
    function questionMarksText(q) {
      if (!q || !exam.value) return "";
      const qtype = q.question_type || "single_correct";
      const byType = (exam.value.marks_by_type && exam.value.marks_by_type[qtype]) || {};
      const pos = q.marks_correct != null ? q.marks_correct : (byType.correct != null ? byType.correct : exam.value.marks_correct);
      const neg = q.marks_negative != null ? q.marks_negative : (byType.negative != null ? byType.negative : (TYPED_QTYPES.has(qtype) ? 0 : exam.value.marks_negative));
      return `+${pos} / -${neg}`;
    }
    const displayedOptions = computed(() => {
      const q = currentQ.value;
      if (!q || TYPED_QTYPES.has(q.question_type) || WRITTEN_QTYPES.has(q.question_type)) return [];
      const opts = q.options || {};
      const presentKeys = OPTION_LETTERS.filter((k) => String(opts[k] || "").trim().length > 0);
      const isContiguous =
        presentKeys.length >= 2 && presentKeys.every((k, idx) => k === OPTION_LETTERS[idx]);
      const minNeed = Number(q.min_render_options || 0);
      if (isContiguous && minNeed <= presentKeys.length) {
        const rawOrder = Array.isArray(q.option_order) && q.option_order.length ? q.option_order : presentKeys;
        const validOrder = rawOrder.filter((k) => k in opts);
        return validOrder.map((canonicalKey, idx) => ({
          canonicalKey,
          displayLabel: OPTION_LETTERS[idx] || canonicalKey,
          text: opts[canonicalKey] || ("Option " + (OPTION_LETTERS[idx] || canonicalKey)),
        }));
      }
      // Missing options / gap / low-confidence Take As-Is: render contiguous A..target letters with placeholder text
      const maxPresentIdx = presentKeys.reduce((m, k) => Math.max(m, OPTION_LETTERS.indexOf(k)), -1);
      const targetLen = Math.min(10, Math.max(4, minNeed, maxPresentIdx + 1));
      return OPTION_LETTERS.slice(0, targetLen).map((canonicalKey) => {
        const txt = String(opts[canonicalKey] || "").trim();
        return {
          canonicalKey,
          displayLabel: canonicalKey,
          text: txt || (q.is_snapshot ? ("Option " + canonicalKey) : "(option text missing in the source PDF)"),
        };
      });
    });
    const localMirrorKey = () => `ef_attempt_${route.params.attemptId}`;
    const submitLocked = computed(() => unlocksInSec.value > 0 && remainingSec.value > 0);
    const submitButtonLabel = computed(() => {
      if (submitLocked.value) {
        const s = Math.max(0, unlocksInSec.value);
        const mins = Math.floor(s / 60);
        const secs = s % 60;
        const pad = (n) => String(n).padStart(2, "0");
        return `Submit unlocks in ${pad(mins)}:${pad(secs)}`;
      }
      return submitting.value ? "Submitting..." : "Submit Test";
    });

    const formattedTimer = computed(() => {
      const s = Math.max(0, remainingSec.value);
      const hrs = Math.floor(s / 3600);
      const mins = Math.floor((s % 3600) / 60);
      const secs = s % 60;
      const pad = (n) => String(n).padStart(2, "0");
      return hrs > 0 ? `${pad(hrs)}:${pad(mins)}:${pad(secs)}` : `${pad(mins)}:${pad(secs)}`;
    });

    const timerStateClass = computed(() => {
      const ratio = totalDurationSec.value > 0 ? remainingSec.value / totalDurationSec.value : 1;
      if (ratio <= 0.1) return "red";
      if (ratio <= 0.25) return "amber";
      return "";
    });

    const counts = computed(() => {
      const c = { answered: 0, not_answered: 0, marked: 0, answered_marked: 0, not_visited: 0 };
      for (const q of questions.value) {
        const st = responses[q.id]?.status || "not_visited";
        c[st] = (c[st] || 0) + 1;
      }
      return c;
    });

    function mirrorLocal() {
      const snap = {
        savedAt: Date.now(),
        responses: Object.values(responses),
      };
      if (typeof localDb !== "undefined" && localDb.isAvailable() && store.user?.id && attempt.value?.id) {
        localDb.saveAttemptMirror(store.user.id, attempt.value.id, snap);
      }
      try {
        localStorage.setItem(localMirrorKey(), JSON.stringify(snap));
      } catch (_) {}
    }

    function updateStatus(qid) {
      const r = responses[qid];
      if (!r) return;
      r.rev = (r.rev || 0) + 1;
      const hasWritten = Boolean(
        String(r.answer_text || "").trim() ||
        (Array.isArray(r.answer_attachments) && r.answer_attachments.length > 0)
      );
      const answered = Boolean(r.chosen_option || hasWritten);
      if (answered && r.marked) r.status = "answered_marked";
      else if (answered) r.status = "answered";
      else if (r.marked) r.status = "marked";
      else r.status = "not_answered";
      mirrorLocal();
    }

    function markVisited(idx) {
      const q = questions.value[idx];
      if (!q) return;
      const r = responses[q.id];
      if (r && r.status === "not_visited") {
        r.status = "not_answered";
      }
    }

    function goTo(idx) {
      if (idx < 0 || idx >= questions.value.length) return;
      flushTypedDebounce();
      currentIdx.value = idx;
      markVisited(idx);
      nextTick(() => renderMathIn(questionCardRef.value));
    }

    function isOptionSelected(opt) {
      const val = currentResp.value?.chosen_option || "";
      if (currentQ.value?.question_type === "multiple_correct") {
        return val.split(",").includes(opt);
      }
      return val === opt;
    }

    function selectOption(opt) {
      const q = currentQ.value;
      if (!q) return;
      if (q.question_type === "multiple_correct") {
        const cur = new Set((responses[q.id].chosen_option || "").split(",").filter(Boolean));
        if (cur.has(opt)) cur.delete(opt);
        else cur.add(opt);
        responses[q.id].chosen_option = Array.from(cur).sort().join(",") || null;
      } else {
        responses[q.id].chosen_option = opt;
      }
      updateStatus(q.id);
    }

    function _commitTypedDraft(qid) {
      const q = questions.value.find((item) => item.id === qid);
      if (!q || !responses[qid]) return;
      const n = Math.max(1, Number(q.blank_count || 1));
      const arr = typedDrafts[qid] || [];
      const parts = [];
      for (let i = 0; i < n; i++) {
        parts.push(String(arr[i] || "").trim());
      }
      const hasAny = parts.some((p) => p.length > 0);
      responses[qid].chosen_option = hasAny ? (n === 1 ? parts[0] : parts.join(" ;; ")) : null;
      updateStatus(qid);
    }

    function flushTypedDebounce() {
      if (typedDebounceTimer) {
        clearTimeout(typedDebounceTimer);
        typedDebounceTimer = null;
      }
      if (pendingTypedQid != null) {
        const qid = pendingTypedQid;
        pendingTypedQid = null;
        _commitTypedDraft(qid);
      }
    }

    function getTypedBlankVal(q, bIdx) {
      if (!q) return "";
      if (!typedDrafts[q.id]) {
        const raw = responses[q.id]?.chosen_option || "";
        const n = Math.max(1, Number(q.blank_count || 1));
        const split = String(raw).split(/\s*;;\s*/);
        const arr = [];
        for (let i = 0; i < n; i++) arr.push(split[i] || "");
        typedDrafts[q.id] = arr;
      }
      return typedDrafts[q.id][bIdx] ?? "";
    }

    function onTypedBlankInput(q, bIdx, val) {
      if (!q) return;
      const n = Math.max(1, Number(q.blank_count || 1));
      if (!typedDrafts[q.id]) {
        getTypedBlankVal(q, bIdx);
      }
      while (typedDrafts[q.id].length < n) typedDrafts[q.id].push("");
      typedDrafts[q.id][bIdx] = String(val ?? "");
      if (typedDebounceTimer) clearTimeout(typedDebounceTimer);
      pendingTypedQid = q.id;
      typedDebounceTimer = setTimeout(() => {
        typedDebounceTimer = null;
        pendingTypedQid = null;
        _commitTypedDraft(q.id);
      }, 300);
    }

    function setNumerical(val) {
      onTypedBlankInput(currentQ.value, 0, val);
    }

    function onWrittenInput(q, val) {
      if (!q || !responses[q.id]) return;
      responses[q.id].answer_text = String(val ?? "").slice(0, 20000);
      updateStatus(q.id);
    }

    function onWrittenKeydown(e, q) {
      if (e.key !== "Tab") return;
      e.preventDefault();
      const el = e.target;
      if (!el) return;
      const start = el.selectionStart || 0;
      const end = el.selectionEnd || 0;
      const cur = el.value || "";
      const next = cur.slice(0, start) + "  " + cur.slice(end);
      onWrittenInput(q, next);
      nextTick(() => {
        el.value = next;
        el.setSelectionRange(start + 2, start + 2);
      });
    }

    async function onAttachmentSelected(e) {
      const f = e.target.files?.[0];
      e.target.value = "";
      const q = currentQ.value;
      if (!f || !q || !responses[q.id]) return;
      const cur = Array.isArray(responses[q.id].answer_attachments) ? responses[q.id].answer_attachments : [];
      if (cur.length >= 5) {
        store.toast("Maximum 5 attachments per question.", "warning");
        return;
      }
      if (f.size > 5 * 1024 * 1024) {
        store.toast("Image exceeds 5 MB limit.", "error");
        return;
      }
      uploadingAttachment.value = true;
      try {
        const fd = new FormData();
        fd.append("kind", "handwritten");
        fd.append("file", f);
        const res = await api.upload("/api/assets/upload", fd);
        const meta = res.asset || res;
        const att = {
          asset_key: meta.asset_key,
          url: meta.url || `/api/assets/${encodeURIComponent(meta.asset_key)}/file`,
          mime_type: meta.mime_type,
          byte_size: meta.byte_size,
          sha256: meta.sha256 || "",
        };
        responses[q.id].answer_attachments = [...cur, att];
        if (typeof localDb !== "undefined" && localDb.isAvailable() && store.user?.id) {
          try {
            await localDb.putAsset(store.user.id, {
              asset_key: att.asset_key,
              blob: f,
              mime_type: att.mime_type || f.type,
              sha256: att.sha256 || "",
              exam_id: exam.value?.id || null,
              question_id: q.id,
            });
          } catch (_) {}
        }
        updateStatus(q.id);
      } catch (err) {
        store.toast(err.message || "Could not upload photo.", "error");
      } finally {
        uploadingAttachment.value = false;
      }
    }

    function removeAttachment(q, idx) {
      if (!q || !responses[q.id] || !Array.isArray(responses[q.id].answer_attachments)) return;
      responses[q.id].answer_attachments.splice(idx, 1);
      updateStatus(q.id);
    }

    function clearOption() {
      const q = currentQ.value;
      if (!q) return;
      if (typedDebounceTimer) {
        clearTimeout(typedDebounceTimer);
        typedDebounceTimer = null;
      }
      pendingTypedQid = null;
      if (TYPED_QTYPES.has(q.question_type)) {
        const n = Math.max(1, Number(q.blank_count || 1));
        typedDrafts[q.id] = Array(n).fill("");
      }
      responses[q.id].chosen_option = null;
      responses[q.id].answer_text = null;
      responses[q.id].answer_attachments = [];
      updateStatus(q.id);
    }

    function toggleMark() {
      const q = currentQ.value;
      if (!q) return;
      responses[q.id].marked = !responses[q.id].marked;
      updateStatus(q.id);
    }

    function nextQuestion() {
      if (currentIdx.value < questions.value.length - 1) goTo(currentIdx.value + 1);
    }

    function prevQuestion() {
      if (currentIdx.value > 0) goTo(currentIdx.value - 1);
    }

    function parseUtcMs(iso) {
      if (!iso) return NaN;
      return new Date(iso.endsWith("Z") ? iso : iso + "Z").getTime();
    }

    function triggerUnlockFeedback() {
      if (!wasSubmitLocked || unlockToastShown) return;
      unlockToastShown = true;
      wasSubmitLocked = false;
      submitPulse.value = true;
      clearTimeout(pulseTimer);
      pulseTimer = setTimeout(() => { submitPulse.value = false; }, 2200);
      store.toast("Submit button is now unlocked.", "success");
      submitLiveAnnouncement.value = "Submit button is now unlocked. You can now submit your test.";
    }

    function syncServerClock(att, isInitial = false) {
      if (att.ends_at && att.server_now) {
        const serverNowMs = parseUtcMs(att.server_now);
        const endsMs = parseUtcMs(att.ends_at);
        const offset = serverNowMs - Date.now();
        serverDeadlineMs = endsMs - offset;
        remainingSec.value = Math.max(0, Math.floor((serverDeadlineMs - Date.now()) / 1000));
        if (att.submit_unlock_at) {
          const unlockMs = parseUtcMs(att.submit_unlock_at);
          serverUnlockAtMs = unlockMs - offset;
          if (Date.now() < serverUnlockAtMs && Date.now() < serverDeadlineMs) {
            unlocksInSec.value = Math.max(1, Math.ceil((serverUnlockAtMs - Date.now()) / 1000));
          } else {
            unlocksInSec.value = 0;
          }
        } else {
          serverUnlockAtMs = 0;
          unlocksInSec.value = 0;
        }
      } else {
        remainingSec.value = att.remaining_sec ?? totalDurationSec.value;
        serverDeadlineMs = Date.now() + remainingSec.value * 1000;
        if (att.submit_locked && typeof att.unlocks_in_sec === "number" && att.unlocks_in_sec > 0) {
          serverUnlockAtMs = Date.now() + att.unlocks_in_sec * 1000;
          unlocksInSec.value = att.unlocks_in_sec;
        } else {
          serverUnlockAtMs = 0;
          unlocksInSec.value = 0;
        }
      }
      if (isInitial) {
        wasSubmitLocked = unlocksInSec.value > 0 && remainingSec.value > 0;
        unlockToastShown = false;
      } else if (wasSubmitLocked && unlocksInSec.value === 0 && remainingSec.value > 0) {
        triggerUnlockFeedback();
      }
    }

    async function saveProgress() {
      if (!attempt.value || attempt.value.status === "submitted") return;
      flushTypedDebounce();
      mirrorLocal();
      const payload = {
        time_spent_sec: elapsedSec.value,
        tab_switches: tabSwitches.value,
        responses: Object.values(responses),
      };
      if (!navigator.onLine) {
        if (typeof localDb !== "undefined" && localDb.isAvailable() && store.user?.id) {
          await localDb.enqueueOutbox(store.user.id, attempt.value.id, payload);
        }
        syncStatus.value = "Offline, will sync";
        return;
      }
      try {
        const res = await api.post(`/api/attempts/${attempt.value.id}/autosave`, payload);
        if (res.expired) {
          localStorage.removeItem(localMirrorKey());
        if (typeof localDb !== "undefined" && localDb.isAvailable() && store.user?.id) {
          await localDb.deleteAttemptMirror(store.user.id, attempt.value.id);
          await localDb.removeOutbox(store.user.id, attempt.value.id);
        }
          if (typeof localDb !== "undefined" && localDb.isAvailable() && store.user?.id) {
            await localDb.deleteAttemptMirror(store.user.id, attempt.value.id);
            await localDb.removeOutbox(store.user.id, attempt.value.id);
          }
          clearInterval(tickTimer);
          clearInterval(autosaveTimer);
          store.toast("Time's up! Your test was finalized automatically.", "info");
          router.replace(`/solutions?attempt=${attempt.value.id}`);
          return;
        }
        if (typeof localDb !== "undefined" && localDb.isAvailable() && store.user?.id) {
          await localDb.removeOutbox(store.user.id, attempt.value.id);
        }
        syncStatus.value = "Saved";
        if (res.server_now && res.ends_at) {
          syncServerClock(res, false);
        } else if (typeof res.remaining_sec === "number") {
          remainingSec.value = res.remaining_sec;
          serverDeadlineMs = Date.now() + res.remaining_sec * 1000;
        }
        lastSavedLabel.value = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
      } catch (_) {
        if (typeof localDb !== "undefined" && localDb.isAvailable() && store.user?.id) {
          await localDb.enqueueOutbox(store.user.id, attempt.value.id, payload);
        }
        syncStatus.value = "Offline, will sync";
      }
    }

    function openSubmitConfirm() {
      if (submitLocked.value || submitting.value) return;
      flushTypedDebounce();
      submitModalOpen.value = true;
    }

    function confirmSubmitNow() {
      if (submitLocked.value || submitting.value) return;
      flushTypedDebounce();
      submitModalOpen.value = false;
      submitTest(false);
    }

    async function submitTest(isAuto = false) {
      if (submitting.value) return;
      if (!isAuto && submitLocked.value) return;
      flushTypedDebounce();
      submitting.value = true;
      try {
        const res = await api.post(`/api/attempts/${attempt.value.id}/submit`, {
          time_spent_sec: elapsedSec.value,
          tab_switches: tabSwitches.value,
          responses: Object.values(responses),
        });
        localStorage.removeItem(localMirrorKey());
        if (typeof localDb !== "undefined" && localDb.isAvailable() && store.user?.id) {
          await localDb.deleteAttemptMirror(store.user.id, attempt.value.id);
          await localDb.removeOutbox(store.user.id, attempt.value.id);
        }
        if (res.is_personal_best) {
          if (typeof window.confetti !== "function" && window.EfVendor?.ensureConfetti) {
            await window.EfVendor.ensureConfetti().catch(() => null);
          }
          if (typeof window.confetti === "function") {
            window.confetti({ particleCount: 90, spread: 70, origin: { y: 0.6 } });
          }
          document.querySelectorAll("body > canvas").forEach((el) => {
            el.setAttribute("aria-hidden", "true");
            el.setAttribute("role", "presentation");
          });
          store.toast("New Personal Best! Great job!", "success");
        } else {
          store.toast("Test submitted! View your solutions and error analysis.", "success");
        }
        router.push(`/solutions?attempt=${attempt.value.id}`);
      } catch (err) {
        submitting.value = false;
        if (err && err.status === 403 && err.code === "submit_locked") {
          submitModalOpen.value = false;
          wasSubmitLocked = true;
          unlockToastShown = false;
          if (err.data?.server_now || err.data?.submit_unlock_at) {
            syncServerClock({
              server_now: err.data.server_now,
              submit_unlock_at: err.data.submit_unlock_at,
              ends_at: attempt.value?.ends_at,
              submit_locked: true,
              unlocks_in_sec: err.data.unlocks_in_sec,
            }, false);
          } else if (typeof err.data?.unlocks_in_sec === "number") {
            serverUnlockAtMs = Date.now() + err.data.unlocks_in_sec * 1000;
            unlocksInSec.value = Math.max(1, err.data.unlocks_in_sec);
          }
          try {
            const latest = await api.get(`/api/attempts/${attempt.value.id}`);
            if (latest?.attempt) {
              attempt.value = latest.attempt;
              syncServerClock(latest.attempt, false);
            }
          } catch (_) {}
          const s = Math.max(0, unlocksInSec.value);
          const pad = (n) => String(n).padStart(2, "0");
          store.toast(
            `Submit is still locked by server time. Unlocks in ${pad(Math.floor(s / 60))}:${pad(s % 60)}.`,
            "warning"
          );
          return;
        }
        store.toast(err.message, "error");
      }
    }

    function toggleFullscreen() {
      if (!document.fullscreenElement) {
        document.documentElement.requestFullscreen?.().catch(() => {});
        isFullscreen.value = true;
      } else {
        document.exitFullscreen?.().catch(() => {});
        isFullscreen.value = false;
      }
    }

    function onVisibilityChange() {
      if (document.hidden && attempt.value?.status === "in_progress") {
        tabSwitches.value += 1;
        store.toast("Tab switch detected and recorded.", "error");
      } else if (!document.hidden) {
        saveProgress();
      }
    }

    function onKeyDown(e) {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const active = document.activeElement;
      if (active && (["INPUT", "TEXTAREA", "SELECT"].includes(active.tagName) || active.isContentEditable)) return;
      if (submitModalOpen.value) return;
      const k = e.key.toUpperCase();
      const opts = displayedOptions.value;
      if (opts.length > 0) {
        const letterIdx = OPTION_LETTERS.indexOf(k);
        if (letterIdx >= 0 && letterIdx < opts.length) {
          selectOption(opts[letterIdx].canonicalKey);
          return;
        }
        if (/^[1-9]$/.test(e.key)) {
          const numIdx = parseInt(e.key, 10) - 1;
          if (numIdx >= 0 && numIdx < opts.length) {
            selectOption(opts[numIdx].canonicalKey);
          }
          return;
        }
      }
      if (k === "N") nextQuestion();
      else if (k === "P") prevQuestion();
      else if (k === "M") toggleMark();
      else if (k === "C") clearOption();
    }

    onMounted(async () => {
      try {
        const res = await api.get(`/api/attempts/${route.params.attemptId}`);
        attempt.value = res.attempt;
        exam.value = res.exam;
        if (attempt.value.status === "submitted") {
          store.toast("Test time ended — moved to Completed Tests.", "info");
          router.replace(`/solutions?attempt=${attempt.value.id}`);
          return;
        }
        questions.value = res.questions || [];
        Object.keys(groupsMap).forEach((k) => { delete groupsMap[k]; });
        (res.groups || []).forEach((g) => {
          if (!g) return;
          if (g.group_id) groupsMap[g.group_id] = g;
          if (g.group_key) groupsMap[g.group_key] = g;
          if (g.id != null) groupsMap[g.id] = g;
        });
        totalDurationSec.value = (exam.value.duration_min || 60) * 60;
        elapsedSec.value = attempt.value.time_spent_sec || 0;
        tabSwitches.value = attempt.value.tab_switches || 0;
        syncServerClock(attempt.value, true);

        for (const q of questions.value) {
          responses[q.id] = q.response || {
            question_id: q.id,
            chosen_option: null,
            answer_text: null,
            answer_attachments: [],
            status: "not_visited",
            marked: false,
            time_spent_sec: 0,
            rev: 0,
          };
        }

        // Flush any queued offline outbox first, then reconcile IndexedDB + legacy localStorage mirror using integer rev
        if (typeof localDb !== "undefined" && localDb.isAvailable() && store.user?.id) {
          if (navigator.onLine) {
            try {
              await localDb.flushOutbox(store.user.id, (url, body) => api.post(url, body));
            } catch (_) {}
          }
          try {
            const idbMirror = await localDb.loadAttemptMirror(store.user.id, attempt.value.id);
            for (const lr of idbMirror?.responses || []) {
              const cur = responses[lr.question_id];
              if (cur && (lr.rev || 0) > (cur.rev || 0)) {
                Object.assign(cur, lr);
              }
            }
          } catch (_) {}
        }
        try {
          const rawLocal = localStorage.getItem(localMirrorKey());
          if (rawLocal) {
            const parsed = JSON.parse(rawLocal);
            for (const lr of parsed.responses || []) {
              const cur = responses[lr.question_id];
              if (cur && (lr.rev || 0) > (cur.rev || 0)) {
                Object.assign(cur, lr);
              }
            }
          }
        } catch (_) {}

        markVisited(0);
        loading.value = false;
        await nextTick();
        renderMathIn(questionCardRef.value);

        // Server-authoritative countdown tick
        tickTimer = setInterval(() => {
          const nowMs = Date.now();
          const secsLeft = Math.max(0, Math.floor((serverDeadlineMs - nowMs) / 1000));
          remainingSec.value = secsLeft;
          elapsedSec.value += 1;
          const cq = currentQ.value;
          if (cq && responses[cq.id]) {
            responses[cq.id].time_spent_sec = (responses[cq.id].time_spent_sec || 0) + 1;
          }
          if (serverUnlockAtMs > 0 && nowMs < serverUnlockAtMs && secsLeft > 0) {
            unlocksInSec.value = Math.max(1, Math.ceil((serverUnlockAtMs - nowMs) / 1000));
            wasSubmitLocked = true;
          } else {
            unlocksInSec.value = 0;
            if (secsLeft > 0 && wasSubmitLocked) {
              triggerUnlockFeedback();
            }
          }
          if (secsLeft <= 0) {
            clearInterval(tickTimer);
            submitTest(true);
          }
        }, 1000);

        async function onBackOnline() {
          if (typeof localDb !== "undefined" && localDb.isAvailable() && store.user?.id) {
            try {
              await localDb.flushOutbox(store.user.id, (u, b) => api.post(u, b));
            } catch (_) {}
          }
          await saveProgress();
        }

        autosaveTimer = setInterval(saveProgress, 5000);
        resyncTimer = setInterval(saveProgress, 30000);
        window.addEventListener("online", onBackOnline);
        ExamRunnerView._onBackOnline = onBackOnline;
        document.addEventListener("visibilitychange", onVisibilityChange);
        window.addEventListener("keydown", onKeyDown);
      } catch (err) {
        store.toast(err.message, "error");
        loading.value = false;
      }
    });

    onUnmounted(() => {
      clearTimeout(pulseTimer);
      clearTimeout(typedDebounceTimer);
      flushTypedDebounce();
      clearInterval(tickTimer);
      clearInterval(autosaveTimer);
      clearInterval(resyncTimer);
      if (ExamRunnerView._onBackOnline) {
        window.removeEventListener("online", ExamRunnerView._onBackOnline);
      }
      document.removeEventListener("visibilitychange", onVisibilityChange);
      window.removeEventListener("keydown", onKeyDown);
      saveProgress();
    });

    function paletteStateText(qId) {
      const st = responses[qId]?.status || "not_visited";
      if (st === "answered_marked") return "answered, marked";
      if (st === "answered") return "answered";
      if (st === "marked") return "marked";
      if (st === "not_answered") return "not answered";
      return "not visited";
    }

    function paletteIcon(qId) {
      const st = responses[qId]?.status || "not_visited";
      if (st === "answered_marked") return "bi-bookmark-check-fill";
      if (st === "answered") return "bi-check-lg";
      if (st === "marked") return "bi-bookmark-fill";
      if (st === "not_answered") return "bi-dash";
      return "";
    }

    return {
      paletteStateText,
      paletteIcon,
      loading,
      attempt,
      exam,
      questions,
      responses,
      currentIdx,
      currentQ,
      currentGroup,
      lowConfQuestionCount,
      currentResp,
      isCurrentTyped,
      isCurrentWritten,
      writtenPreview,
      writtenWordCount,
      writtenWordClass,
      uploadingAttachment,
      onWrittenInput,
      onWrittenKeydown,
      onAttachmentSelected,
      removeAttachment,
      blankIndices,
      canClearCurrent,
      questionMarksText,
      getTypedBlankVal,
      onTypedBlankInput,
      flushTypedDebounce,
      displayedOptions,
      remainingSec,
      formattedTimer,
      timerStateClass,
      tabSwitches,
      counts,
      submitModalOpen,
      cropZoomOpen,
      submitting,
      submitLocked,
      unlocksInSec,
      submitButtonLabel,
      submitPulse,
      submitLiveAnnouncement,
      openSubmitConfirm,
      confirmSubmitNow,
      isFullscreen,
      runnerHelpOpen,
      syncStatus,
      lastSavedLabel,
      questionCardRef,
      goTo,
      isOptionSelected,
      selectOption,
      setNumerical,
      clearOption,
      toggleMark,
      nextQuestion,
      prevQuestion,
      submitTest,
      toggleFullscreen,
    };
  },
};
if (typeof window !== "undefined") window.ExamRunnerView = ExamRunnerView;
