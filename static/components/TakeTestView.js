/* Section 2: Take Test (PDF/Markdown Import, Review & Publish, Crop Tool & Test Library) */

const TakeTestView = {
  template: `
    <div>
      <div class="d-flex flex-wrap justify-content-between align-items-center gap-3 mb-4">
        <div>
          <h2 class="mb-1">Take Test</h2>
          <p class="text-muted mb-0">Upload a question PDF or paste Markdown, review the questions, and launch a timed mock.</p>
        </div>
        <div class="btn-group" role="group" aria-label="Exam duration type">
          <button
            v-for="t in examTypes"
            :key="t.key"
            class="btn"
            :class="activeType === t.key ? 'btn-ef-primary' : 'btn-outline-secondary'"
            @click="switchType(t.key)"
          >
            <i class="bi bi-stopwatch me-1"></i>{{ t.label }}
          </button>
        </div>
      </div>

      <!-- Review & Fix Split Screen -->
      <div v-if="reviewDraft" class="ef-card mb-4">
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 pb-3 mb-3 border-bottom">
          <div>
            <h4 class="mb-0">Review &amp; Fix Extracted Questions</h4>
            <small class="text-muted">Verify options, crop diagrams/snapshots, or tag subjects before publishing.</small>
          </div>
          <div class="d-flex gap-2">
            <button v-if="reviewDraft.source === 'pdf' && reviewDraft.job_id" class="btn btn-outline-warning btn-sm" @click="reparseFresh" :disabled="uploading">
              <i class="bi bi-arrow-repeat me-1"></i>{{ uploading ? 'Re-parsing...' : 'Reparse PDF (skip cache)' }}
            </button>
            <button class="btn btn-outline-secondary btn-sm" @click="reviewDraft = null">Cancel</button>
            <button class="btn btn-ef-primary btn-sm" @click="publishExam" :disabled="publishing">
              <i class="bi bi-check-lg me-1"></i>{{ publishing ? 'Publishing...' : 'Publish Test (' + reviewDraft.questions.length + ' Qs)' }}
            </button>
          </div>
        </div>

        <!-- Validation Report Banner -->
        <div v-if="reviewDraft.validation_banner || reviewDraft.validation_report" class="alert py-2 small d-flex flex-wrap justify-content-between align-items-center gap-2" :class="(reviewDraft.validation_report?.duplicate_numbers?.length || reviewDraft.validation_report?.missing_numbers?.length || (reviewDraft.validation_banner && reviewDraft.validation_banner !== 'Format V1 verified')) ? 'alert-warning' : 'alert-info'">
          <div>
            <i class="bi bi-clipboard-check me-1"></i>
            <strong>{{ reviewDraft.validation_banner || reviewDraft.validation_report?.summary_banner || ('Parsed ' + reviewDraft.questions.length + ' questions') }}</strong>
            <span v-if="reviewDraft.cache_hit" class="badge bg-success ms-2">Instant Cache Hit</span>
            <span v-if="reviewDraft.has_answer_key" class="badge bg-primary ms-2">Answer Key Included</span>
          </div>
          <div v-if="reviewDraft.validation_report.low_confidence_ids?.length" class="d-flex flex-wrap gap-1 align-items-center">
            <span class="text-muted">Jump to:</span>
            <button
              v-for="qnum in reviewDraft.validation_report.low_confidence_ids"
              :key="qnum"
              class="btn btn-xs btn-warning py-0 px-2"
              @click="jumpToQuestion(qnum)"
            >Q{{ qnum }}</button>
          </div>
        </div>

        <!-- Exam Settings Row -->
        <div class="row g-2 mb-3">
          <div class="col-md-4">
            <label class="form-label small fw-semibold">Test Title</label>
            <input type="text" class="form-control form-control-sm" v-model="reviewDraft.title" />
          </div>
          <div class="col-6 col-md-2">
            <label class="form-label small fw-semibold">Marks (+)</label>
            <input type="number" step="0.5" class="form-control form-control-sm" v-model.number="reviewDraft.marks_correct" />
          </div>
          <div class="col-6 col-md-2">
            <label class="form-label small fw-semibold">Negative (-)</label>
            <input type="number" step="0.25" class="form-control form-control-sm" v-model.number="reviewDraft.marks_negative" />
          </div>
          <div class="col-md-4 d-flex align-items-end gap-3 pb-1">
            <div class="form-check">
              <input class="form-check-input" type="checkbox" id="shufQ" v-model="reviewDraft.shuffle_questions" />
              <label class="form-check-label small" for="shufQ">Shuffle Qs</label>
            </div>
            <div class="form-check">
              <input class="form-check-input" type="checkbox" id="shufO" v-model="reviewDraft.shuffle_options" />
              <label class="form-check-label small" for="shufO">Shuffle Options</label>
            </div>
          </div>
        </div>

        <!-- Side-by-Side Split: PDF Page Preview + Manual Crop (Left) | Question Editor (Right) -->
        <div class="row g-3">
          <div class="col-lg-5">
            <div class="border rounded p-2 bg-body-tertiary">
              <div class="d-flex flex-wrap justify-content-between align-items-center mb-2 gap-2">
                <span class="small fw-semibold">
                  Page {{ activePageIdx + 1 }} / {{ reviewDraft.page_images.length || 1 }}
                  <span v-if="cropTargetIdx !== null" class="badge bg-warning text-dark ms-1">Drag to Crop for Q{{ reviewDraft.questions[cropTargetIdx]?.number }}</span>
                </span>
                <div class="d-flex align-items-center gap-1">
                  <select class="form-select form-select-sm py-0" style="width: auto; font-size: 0.75rem;" v-model="reparseMode">
                    <option value="1col">1-Col</option>
                    <option value="2col">2-Col</option>
                    <option value="ocr">OCR</option>
                  </select>
                  <button
                    class="btn btn-outline-primary btn-sm py-0 px-2"
                    style="font-size: 0.75rem;"
                    :disabled="reparsingPage || !reviewDraft.job_id"
                    @click="reparseCurrentPage"
                  >{{ reparsingPage ? 'Re-parsing...' : 'Re-parse this page' }}</button>
                  <div class="btn-group btn-group-sm" v-if="reviewDraft.page_images.length > 1">
                    <button class="btn btn-outline-secondary" :disabled="activePageIdx <= 0" @click="activePageIdx--">&laquo;</button>
                    <button class="btn btn-outline-secondary" :disabled="activePageIdx >= reviewDraft.page_images.length - 1" @click="activePageIdx++">&raquo;</button>
                  </div>
                </div>
              </div>
              <div
                class="text-center select-none"
                style="max-height: 600px; overflow: auto; user-select: none;"
              >
                <div
                  v-if="reviewDraft.page_images[activePageIdx]"
                  class="position-relative d-inline-block"
                  :style="{ touchAction: cropTargetIdx !== null ? 'none' : 'auto' }"
                  @pointerdown="startCrop"
                  @pointermove="moveCrop"
                  @pointerup="endCrop"
                  @pointercancel="endCrop"
                >
                  <img
                    ref="cropImgRef"
                    :src="'/uploads/' + reviewDraft.page_images[activePageIdx]"
                    class="img-fluid rounded border"
                    draggable="false"
                    alt="PDF page preview"
                  />
                  <div
                    v-if="cropBox.active"
                    class="position-absolute border border-2 border-primary bg-primary bg-opacity-25"
                    :style="{ left: cropBox.left + 'px', top: cropBox.top + 'px', width: cropBox.width + 'px', height: cropBox.height + 'px', pointerEvents: 'none' }"
                  ></div>
                </div>
                <div v-else class="text-muted py-5 small">No page preview available.</div>
              </div>
            </div>
          </div>

          <div class="col-lg-7" style="max-height: 650px; overflow-y: auto;">
            <div class="d-flex justify-content-between align-items-center mb-2">
              <span class="small text-muted">{{ lowConfCount }} low-confidence questions flagged</span>
              <div class="d-flex gap-2">
                <button class="btn btn-sm btn-outline-secondary" @click="addSnapshotQuestion">
                  <i class="bi bi-crop me-1"></i>New Snapshot Q
                </button>
                <button class="btn btn-sm btn-outline-primary" @click="addBlankQuestion">
                  <i class="bi bi-plus-lg me-1"></i>Add Question
                </button>
              </div>
            </div>

            <div
              v-for="(q, idx) in reviewDraft.questions"
              :key="q._uid || q.id || ('q-' + q.number + '-' + idx)"
              :id="'review-q-' + q.number"
              class="border rounded p-3 mb-3"
              :class="q.low_confidence ? 'border-warning' : ''"
              @focusin="syncPreviewPage(q)"
            >
              <div class="d-flex flex-wrap justify-content-between align-items-center mb-2 gap-2">
                <div class="d-flex align-items-center gap-2">
                  <span class="badge ef-badge-accent">Q{{ q.number }}</span>
                  <span class="badge" :class="q.confidence >= 0.75 ? 'bg-success-subtle text-success' : 'bg-warning text-dark'">
                    {{ Math.round((q.confidence || 1) * 100) }}% conf
                  </span>
                  <span v-if="q.is_snapshot" class="badge bg-info text-dark">Snapshot</span>
                </div>
                <div class="btn-group btn-group-sm">
                  <button
                    class="btn"
                    :class="cropTargetIdx === idx ? 'btn-warning' : 'btn-outline-secondary'"
                    @click="cropTargetIdx = (cropTargetIdx === idx ? null : idx)"
                    title="Draw rectangle on PDF page to crop image"
                  >
                    <i class="bi bi-crop"></i>
                  </button>
                  <button class="btn btn-outline-secondary" v-if="idx < reviewDraft.questions.length - 1" @click="mergeWithNext(idx)">Merge</button>
                  <button class="btn btn-outline-secondary" @click="splitQuestion(idx)">Split</button>
                  <button class="btn btn-outline-danger" @click="removeQuestion(idx)"><i class="bi bi-trash"></i></button>
                </div>
              </div>

              <div class="row g-2 mb-2">
                <div class="col-4">
                  <select class="form-select form-select-sm" v-model="q.question_type">
                    <option value="single_correct">Single Correct</option>
                    <option value="multiple_correct">Multiple Correct</option>
                    <option value="numerical">Numerical</option>
                    <option value="true_false">True / False</option>
                    <option value="assertion_reason">Assertion-Reason</option>
                    <option value="match_following">Match Following</option>
                    <option value="passage">Passage</option>
                    <option value="fill_blank">Fill Blank</option>
                  </select>
                </div>
                <div class="col-3">
                  <input type="text" class="form-control form-control-sm" v-model="q.subject" placeholder="Subject" />
                </div>
                <div class="col-3">
                  <input type="text" class="form-control form-control-sm" v-model="q.topic" placeholder="Topic" />
                </div>
                <div class="col-2">
                  <select class="form-select form-select-sm" v-model="q.difficulty">
                    <option :value="null">Diff</option>
                    <option value="Easy">Easy</option>
                    <option value="Medium">Medium</option>
                    <option value="Hard">Hard</option>
                  </select>
                </div>
              </div>

              <div v-if="q.passage" class="alert alert-light border small py-1 px-2 mb-2">
                <strong>Passage:</strong> {{ q.passage }}
              </div>

              <textarea class="form-control form-control-sm mb-2" rows="2" v-model="q.text" placeholder="Question text"></textarea>

              <div v-if="q.image_path" class="mb-2">
                <img :src="'/uploads/' + q.image_path" class="img-thumbnail" style="max-height: 120px;" alt="Question diagram" />
              </div>

              <div class="row g-2 mb-2" v-if="q.question_type !== 'numerical'">
                <div class="col-6" v-for="opt in ['A', 'B', 'C', 'D']" :key="opt">
                  <div class="input-group input-group-sm">
                    <span class="input-group-text fw-bold">{{ opt }}</span>
                    <input type="text" class="form-control" v-model="q.options[opt]" />
                  </div>
                </div>
              </div>

              <div class="d-flex align-items-center gap-2">
                <span class="small text-muted">Answer:</span>
                <input v-if="q.question_type === 'numerical' || q.question_type === 'fill_blank'" type="text" class="form-control form-control-sm" style="max-width: 140px;" v-model="q.correct_option" placeholder="Exact value" />
                <div v-else class="btn-group btn-group-sm">
                  <button
                    v-for="opt in ['A', 'B', 'C', 'D']"
                    :key="opt"
                    type="button"
                    class="btn"
                    :class="q.correct_option === opt ? 'btn-success' : 'btn-outline-secondary'"
                    @click="q.correct_option = (q.correct_option === opt ? null : opt)"
                  >{{ opt }}</button>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- PDF Upload Zone -->
      <div v-else class="ef-card mb-4">
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
          <div>
            <h5 class="mb-1">Create a test from questions</h5>
            <p class="text-muted small mb-0">Upload a PDF or paste Markdown with numbered questions and A–D options. Each import starts a fresh review draft.</p>
          </div>
          <div class="d-flex flex-wrap gap-2">
            <button class="btn btn-outline-secondary btn-sm" @click="clearPdfCache" :disabled="clearingCache">
              <i class="bi bi-arrow-counterclockwise me-1"></i>{{ clearingCache ? 'Clearing...' : 'Clear PDF cache' }}
            </button>
            <button class="btn btn-outline-primary btn-sm" @click="showMarkdown = !showMarkdown">
              <i class="bi bi-markdown me-1"></i>{{ showMarkdown ? 'Use PDF upload' : 'Paste Markdown' }}
            </button>
          </div>
        </div>
        <div v-if="showMarkdown" class="mb-3">
          <label for="markdownQuestions" class="form-label small fw-semibold">Markdown question paper</label>
          <textarea id="markdownQuestions" class="form-control font-monospace" rows="14" maxlength="1000000"
            v-model="markdownText" placeholder="# Test title&#10;&#10;## Physics&#10;Q1. Question text with math like $x^2 + y^2 = z^2$&#10;A) Option A&#10;B) Option B&#10;C) Option C&#10;D) Option D&#10;&#10;## Answer Key&#10;1. A&#10;&#10;## Solutions&#10;S1. Explanation"></textarea>
          <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mt-2">
            <small class="text-muted">LaTeX and Unicode are preserved. You can review and edit parsed questions before publishing.</small>
            <button class="btn btn-ef-primary btn-sm" @click="parseMarkdown" :disabled="uploading || !markdownText.trim()">
              {{ uploading ? 'Parsing...' : 'Parse Markdown' }}
            </button>
          </div>
        </div>
        <template v-else>
        <div v-if="ocrAvailable" class="d-flex justify-content-end align-items-center gap-2 mb-2">
          <label for="ocrLangSel" class="small text-muted mb-0">OCR Language:</label>
          <select id="ocrLangSel" class="form-select form-select-sm" style="width: auto;" v-model="ocrLang">
            <option v-for="lang in ocrLanguages" :key="lang.code" :value="lang.code">{{ lang.label }}</option>
          </select>
        </div>
        <div
          class="ef-dropzone"
          :class="{ dragging: isDragging }"
          @dragover.prevent="isDragging = true"
          @dragleave.prevent="isDragging = false"
          @drop.prevent="onDropFile"
          @click="$refs.pdfInput.click()"
          @keydown.enter.prevent="$refs.pdfInput.click()"
          @keydown.space.prevent="$refs.pdfInput.click()"
          role="button"
          tabindex="0"
        >
          <input ref="pdfInput" type="file" accept=".pdf,application/pdf" class="d-none" @change="onFileSelected" />
          <i class="bi bi-cloud-arrow-up fs-1 mb-2 d-block" style="color: var(--ef-accent);"></i>
          <h5 class="mb-1">Upload {{ activeTypeLabel }} Question Paper (PDF)</h5>
          <p class="text-muted small mb-2">Drag &amp; drop a PDF here or click to browse (max 25 MB). Background worker + SHA-256 instant cache.</p>
          <span class="btn btn-ef-primary btn-sm">Choose PDF File</span>

          <div v-if="uploading" class="mt-3 mx-auto" style="max-width: 380px;">
            <div class="progress" style="height: 8px;">
              <div
                class="progress-bar progress-bar-striped progress-bar-animated"
                :style="{ width: uploadPct + '%', background: 'var(--ef-accent)' }"
              ></div>
            </div>
            <div class="small text-muted mt-1">{{ uploadStatusText }}</div>
          </div>
        </div>
        </template>
      </div>

      <!-- Test Library -->
      <div class="d-flex justify-content-between align-items-center mb-3">
        <h5 class="mb-0">{{ activeTypeLabel }} Test Library</h5>
        <div class="d-flex align-items-center gap-2">
          <button v-if="trashCount > 0" class="btn btn-sm btn-outline-danger" @click="emptyTrash">
            <i class="bi bi-trash3 me-1"></i>Empty Trash ({{ trashCount }})
          </button>
          <span class="text-muted small">{{ exams.length }} test{{ exams.length === 1 ? '' : 's' }}</span>
        </div>
      </div>

      <div v-if="loadingExams" class="row g-3">
        <div class="col-md-6 col-xl-4" v-for="i in 3" :key="i">
          <div class="ef-card"><div class="ef-skeleton" style="height: 120px;"></div></div>
        </div>
      </div>

      <div v-else-if="exams.length === 0" class="ef-card text-center py-5">
        <i class="bi bi-folder2-open fs-1 text-muted d-block mb-2"></i>
        <h5>No {{ activeTypeLabel }} Tests Yet</h5>
        <p class="text-muted mb-0">Upload a PDF above to create your first {{ activeTypeLabel }} mock test.</p>
      </div>

      <div v-else class="row g-3">
        <div class="col-md-6 col-xl-4" v-for="exam in exams" :key="exam.id">
          <div class="ef-card h-100 d-flex flex-column justify-content-between">
            <div>
              <div class="d-flex justify-content-between align-items-start gap-2 mb-2">
                <h5 class="mb-0">{{ exam.title }}</h5>
                <span class="badge ef-badge-accent">{{ exam.type }}</span>
              </div>
              <div class="d-flex flex-wrap gap-3 small text-muted mb-3">
                <span><i class="bi bi-list-ol me-1"></i>{{ exam.question_count }} Qs</span>
                <span><i class="bi bi-clock me-1"></i>{{ exam.duration_min }} min</span>
                <span><i class="bi bi-award me-1"></i>+{{ exam.marks_correct }} / -{{ exam.marks_negative }}</span>
              </div>
              <div class="small mb-3">
                <span class="text-muted">Attempts:</span> <strong>{{ exam.attempt_count }}</strong>
                <span class="mx-2">·</span>
                <span class="text-muted">Best:</span>
                <strong>{{ exam.best_score !== null ? exam.best_score + ' / ' + exam.max_score : '—' }}</strong>
              </div>
            </div>
            <div class="d-flex gap-2">
              <button class="btn btn-ef-primary btn-sm flex-grow-1" @click="startExam(exam)">
                <i class="bi bi-play-fill me-1"></i>{{ exam.in_progress_attempt_id ? 'Resume Test' : 'Start Test' }}
              </button>
              <button class="btn btn-outline-danger btn-sm" @click="deleteExam(exam.id)" title="Delete test">
                <i class="bi bi-trash"></i>
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  `,

  setup() {
    const { ref, reactive, computed, onMounted } = Vue;
    const router = VueRouter.useRouter();

    const examTypes = [
      { key: "1h", label: "1 Hour Test", duration: 60 },
      { key: "2h", label: "2 Hour Test", duration: 120 },
      { key: "3h", label: "3 Hour Test", duration: 180 },
    ];
    const activeType = ref("1h");
    const ocrLang = ref("eng");
    const ocrAvailable = ref(true);
    const ocrLanguages = ref([{ code: "eng", label: "English (eng)" }]);
    const exams = ref([]);
    const trashCount = ref(0);
    const loadingExams = ref(true);
    const isDragging = ref(false);
    const uploading = ref(false);
    const uploadPct = ref(20);
    const uploadStatusText = ref("Uploading PDF...");
    const publishing = ref(false);
    const reviewDraft = ref(null);
    const showMarkdown = ref(false);
    const markdownText = ref("");
    const clearingCache = ref(false);
    const activePageIdx = ref(0);
    const reparseMode = ref("1col");
    const reparsingPage = ref(false);

    // Manual crop state
    const cropTargetIdx = ref(null);
    const cropImgRef = ref(null);
    const cropBox = reactive({ active: false, startX: 0, startY: 0, left: 0, top: 0, width: 0, height: 0 });

    const activeTypeLabel = computed(() => {
      const found = examTypes.find((t) => t.key === activeType.value);
      return found ? found.label : "1 Hour Test";
    });

    const lowConfCount = computed(() => {
      if (!reviewDraft.value) return 0;
      return reviewDraft.value.questions.filter((q) => q.low_confidence).length;
    });

    async function loadExams() {
      loadingExams.value = true;
      try {
        const res = await api.get(`/api/exams?type=${activeType.value}`);
        exams.value = res.exams || [];
        trashCount.value = res.trash_count || 0;
      } catch (err) {
        store.toast(err.message, "error");
      } finally {
        loadingExams.value = false;
      }
    }

    function switchType(t) {
      activeType.value = t;
      loadExams();
    }

    function onDropFile(e) {
      isDragging.value = false;
      const f = e.dataTransfer?.files?.[0];
      if (f) uploadPdf(f);
    }

    function onFileSelected(e) {
      const f = e.target.files?.[0];
      if (f) uploadPdf(f);
      e.target.value = "";
    }

    function openReviewFromResult(res, fileName) {
      const meta = res.exam_meta || null;
      let targetType = activeType.value;
      if (meta && ["1h", "2h", "3h"].includes(meta.type) && meta.type !== activeType.value) {
        targetType = meta.type;
        activeType.value = targetType;
        loadExams();
        const label = examTypes.find((t) => t.key === targetType)?.label || targetType;
        store.toast(`Switched to ${label} tab from PDF header.`, "info");
      }
      const dur = examTypes.find((t) => t.key === targetType)?.duration || 60;
      reviewDraft.value = {
        job_id: res.job_id || null,
        title: (meta && meta.title) ? meta.title : fileName.replace(/\.pdf$/i, "").replace(/[_-]+/g, " "),
        type: targetType,
        duration_min: dur,
        marks_correct: (meta && meta.marks_correct != null) ? Number(meta.marks_correct) : parseFloat(store.settings.marks_correct || "4"),
        marks_negative: (meta && meta.marks_negative != null) ? Number(meta.marks_negative) : parseFloat(store.settings.marks_negative || "0"),
        shuffle_questions: store.settings.shuffle_questions === "true",
        shuffle_options: store.settings.shuffle_options === "true",
        source: res.source === "markdown" ? "markdown" : "pdf",
        pdf_filename: res.filename,
        page_images: res.page_images || [],
        warnings: res.warnings || [],
        validation_report: res.validation_report || null,
        validation_banner: res.validation_banner || null,
        has_answer_key: Boolean(res.has_answer_key),
        cache_hit: Boolean(res.cache_hit),
        questions: (res.questions || []).map((q, i) => Object.assign({ _uid: `q_${Date.now()}_${i}_${Math.random().toString(36).slice(2, 6)}` }, q)),
      };
      activePageIdx.value = 0;
      uploading.value = false;
      const keyMsg = res.has_answer_key ? " Answer key loaded automatically." : "";
      store.toast(
        res.cache_hit
          ? `Instant cache hit! Ready for review.${keyMsg}`
          : `Extracted ${reviewDraft.value.questions.length} questions.${keyMsg}`,
        "success"
      );
    }

    async function reparseCurrentPage() {
      if (!reviewDraft.value?.job_id) return;
      const pnum = activePageIdx.value + 1;
      reparsingPage.value = true;
      try {
        const res = await api.post("/api/import/reparse-page", {
          job_id: reviewDraft.value.job_id,
          page_number: pnum,
          mode: reparseMode.value,
        });
        const kept = reviewDraft.value.questions.filter((q) => (q.page_number || 1) !== pnum);
        const merged = [...kept, ...(res.questions || [])].sort((a, b) => (a.number || 0) - (b.number || 0));
        reviewDraft.value.questions = merged;
        if (res.questions?.[0]?.page_image_path) {
          reviewDraft.value.page_images[activePageIdx.value] = res.questions[0].page_image_path;
        }
        store.toast(`Re-parsed page ${pnum} in ${reparseMode.value} mode (${(res.questions || []).length} Qs).`, "success");
      } catch (err) {
        store.toast(err.message || "Could not re-parse page.", "error");
      } finally {
        reparsingPage.value = false;
      }
    }

    async function reparseFresh() {
      if (!reviewDraft.value?.job_id) return;
      const fileName = reviewDraft.value.pdf_filename || "Question paper.pdf";
      uploading.value = true;
      uploadPct.value = 10;
      uploadStatusText.value = "Starting a fresh parse without using cache...";
      try {
        const initRes = await api.post("/api/import/reparse", { job_id: reviewDraft.value.job_id });
        reviewDraft.value = null;
        uploadStatusText.value = "Parsing the original PDF again...";
        const poll = setInterval(async () => {
          try {
            const st = await api.get(`/api/import/status/${initRes.job_id}`);
            if (st.total_pages > 0) {
              uploadPct.value = Math.min(95, Math.round((st.pages_done / st.total_pages) * 100));
              uploadStatusText.value = `Parsing page ${st.pages_done} of ${st.total_pages}...`;
            }
            if (st.status === "completed" && st.result) {
              clearInterval(poll);
              openReviewFromResult(st.result, fileName);
            } else if (st.status === "failed") {
              clearInterval(poll);
              uploading.value = false;
              store.toast(st.error || "PDF re-parse failed.", "error");
            }
          } catch (err) {
            clearInterval(poll);
            uploading.value = false;
            store.toast(err.message || "Could not get PDF re-parse status.", "error");
          }
        }, 700);
      } catch (err) {
        uploading.value = false;
        store.toast(err.message || "Could not start a fresh parse.", "error");
      }
    }

    async function uploadPdf(file) {
      if (!file.name.toLowerCase().endsWith(".pdf")) {
        store.toast("Please upload a valid .pdf file.", "error");
        return;
      }
      uploading.value = true;
      uploadPct.value = 15;
      uploadStatusText.value = "Uploading PDF...";
      try {
        const fd = new FormData();
        fd.append("source", "pdf");
        fd.append("exam_type", activeType.value);
        fd.append("ocr_lang", ocrLang.value);
        fd.append("async", "1");
        fd.append("file", file);
        const initRes = await api.upload("/api/import", fd);
        if (initRes.storage_warning) {
          store.toast(initRes.storage_warning, "warning");
        }

        if (initRes.status === "completed" && initRes.result) {
          openReviewFromResult(initRes.result, file.name);
          return;
        }

        // Poll /api/import/status/<job_id> every 700ms
        uploadStatusText.value = "Parsing PDF in background...";
        const poll = setInterval(async () => {
          try {
            const st = await api.get(`/api/import/status/${initRes.job_id}`);
            if (st.total_pages > 0) {
              uploadPct.value = Math.min(95, Math.round((st.pages_done / st.total_pages) * 100));
              uploadStatusText.value = `Parsing page ${st.pages_done} of ${st.total_pages}...`;
            }
            if (st.status === "completed" && st.result) {
              clearInterval(poll);
              openReviewFromResult(st.result, file.name);
            } else if (st.status === "failed") {
              clearInterval(poll);
              uploading.value = false;
              store.toast(st.error || "PDF parse failed.", "error");
            }
          } catch (pollErr) {
            clearInterval(poll);
            uploading.value = false;
            store.toast(pollErr.message || "Import job not found.", "error");
          }
        }, 700);
      } catch (err) {
        uploading.value = false;
        store.toast(err.message, "error");
      }
    }

    async function parseMarkdown() {
      if (!markdownText.value.trim()) return;
      uploading.value = true;
      uploadStatusText.value = "Parsing Markdown...";
      try {
        const res = await api.post("/api/import", {
          source: "markdown",
          exam_type: activeType.value,
          markdown: markdownText.value,
        });
        openReviewFromResult(res, res.exam_meta?.title || "Markdown Test");
        showMarkdown.value = false;
      } catch (err) {
        uploading.value = false;
        store.toast(err.message || "Could not parse Markdown.", "error");
      }
    }

    async function clearPdfCache() {
      clearingCache.value = true;
      try {
        const res = await api.del("/api/import/cache");
        store.toast(res.message || "PDF parse cache cleared.", "success");
      } catch (err) {
        store.toast(err.message || "Could not clear the PDF cache.", "error");
      } finally {
        clearingCache.value = false;
      }
    }

    function startCrop(e) {
      if (cropTargetIdx.value === null || !cropImgRef.value) return;
      const rect = cropImgRef.value.getBoundingClientRect();
      cropBox.active = true;
      cropBox.startX = e.clientX - rect.left;
      cropBox.startY = e.clientY - rect.top;
      cropBox.left = cropBox.startX;
      cropBox.top = cropBox.startY;
      cropBox.width = 0;
      cropBox.height = 0;
    }

    function moveCrop(e) {
      if (!cropBox.active || !cropImgRef.value) return;
      const rect = cropImgRef.value.getBoundingClientRect();
      const curX = Math.max(0, Math.min(rect.width, e.clientX - rect.left));
      const curY = Math.max(0, Math.min(rect.height, e.clientY - rect.top));
      cropBox.left = Math.min(cropBox.startX, curX);
      cropBox.top = Math.min(cropBox.startY, curY);
      cropBox.width = Math.abs(curX - cropBox.startX);
      cropBox.height = Math.abs(curY - cropBox.startY);
    }

    async function endCrop() {
      if (!cropBox.active || !cropImgRef.value) return;
      cropBox.active = false;
      if (cropBox.width < 12 || cropBox.height < 12) return;
      const rect = cropImgRef.value.getBoundingClientRect();
      const pageRel = reviewDraft.value.page_images[activePageIdx.value];
      try {
        const res = await api.post("/api/import/crop", {
          page_image_path: pageRel,
          x: cropBox.left / rect.width,
          y: cropBox.top / rect.height,
          w: cropBox.width / rect.width,
          h: cropBox.height / rect.height,
        });
        const q = reviewDraft.value.questions[cropTargetIdx.value];
        q.image_path = res.image_path;
        q.is_snapshot = true;
        cropTargetIdx.value = null;
        store.toast(`Cropped image attached to Q${q.number}!`, "success");
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    function jumpToQuestion(qnum) {
      document.getElementById("review-q-" + qnum)?.scrollIntoView({ behavior: "smooth", block: "center" });
    }

    function syncPreviewPage(q) {
      if (q.page_number && q.page_number >= 1) {
        activePageIdx.value = Math.min(q.page_number - 1, Math.max(0, reviewDraft.value.page_images.length - 1));
      }
    }

    function addBlankQuestion() {
      const qs = reviewDraft.value.questions;
      const nextNum = qs.length ? qs[qs.length - 1].number + 1 : 1;
      qs.push({
        number: nextNum,
        question_type: "single_correct",
        text: "",
        options: { A: "", B: "", C: "", D: "" },
        correct_option: null,
        subject: "General",
        topic: "General",
        confidence: 1.0,
        low_confidence: false,
      });
    }

    function addSnapshotQuestion() {
      const qs = reviewDraft.value.questions;
      const nextNum = qs.length ? qs[qs.length - 1].number + 1 : 1;
      qs.push({
        number: nextNum,
        question_type: "single_correct",
        text: `Snapshot Question ${nextNum}`,
        options: { A: "Option A", B: "Option B", C: "Option C", D: "Option D" },
        correct_option: null,
        image_path: reviewDraft.value.page_images[activePageIdx.value] || null,
        is_snapshot: true,
        subject: "General",
        topic: "General",
        confidence: 1.0,
        low_confidence: false,
      });
      cropTargetIdx.value = qs.length - 1;
      store.toast("Drag a rectangle on the PDF page to crop this question.", "info");
    }

    function mergeWithNext(idx) {
      const qs = reviewDraft.value.questions;
      if (idx >= qs.length - 1) return;
      qs[idx].text = (qs[idx].text + "\n" + qs[idx + 1].text).trim();
      qs.splice(idx + 1, 1);
    }

    function splitQuestion(idx) {
      const qs = reviewDraft.value.questions;
      const parts = qs[idx].text.split(/\n+/);
      if (parts.length < 2) {
        store.toast("Add a newline where you want to split the question.", "info");
        return;
      }
      const mid = Math.ceil(parts.length / 2);
      const secondText = parts.slice(mid).join("\n").trim();
      qs[idx].text = parts.slice(0, mid).join("\n").trim();
      qs.splice(idx + 1, 0, {
        number: qs[idx].number + 1,
        question_type: qs[idx].question_type || "single_correct",
        text: secondText,
        options: { A: "", B: "", C: "", D: "" },
        correct_option: null,
        subject: qs[idx].subject || "General",
        topic: qs[idx].topic || "General",
        confidence: 0.8,
        low_confidence: false,
      });
    }

    function removeQuestion(idx) {
      reviewDraft.value.questions.splice(idx, 1);
    }

    async function publishExam() {
      if (!reviewDraft.value || reviewDraft.value.questions.length === 0) return;
      publishing.value = true;
      try {
        await api.post("/api/exams/publish", reviewDraft.value);
        store.toast("Test published to your library!", "success");
        reviewDraft.value = null;
        await loadExams();
      } catch (err) {
        store.toast(err.message, "error");
      } finally {
        publishing.value = false;
      }
    }

    async function startExam(exam) {
      try {
        const res = await api.post(`/api/exams/${exam.id}/attempts`, {});
        router.push(`/exam/${res.attempt_id}`);
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function deleteExam(examId) {
      try {
        await api.del(`/api/exams/${examId}`);
        store.toast("Test moved to trash.", "info", async () => {
          await api.post(`/api/exams/${examId}/restore`, {});
          loadExams();
        });
        loadExams();
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function emptyTrash() {
      try {
        const res = await api.post("/api/exams/empty-trash", {});
        store.toast(`Permanently deleted ${res.purged} test(s) from trash.`, "success");
        loadExams();
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    onMounted(async () => {
      loadExams();
      try {
        const cfg = await api.get("/api/config");
        ocrAvailable.value = Boolean(cfg.ocr_available);
        if (Array.isArray(cfg.ocr_languages) && cfg.ocr_languages.length) {
          ocrLanguages.value = cfg.ocr_languages;
          ocrLang.value = cfg.ocr_languages[0].code;
        }
      } catch (_) {}
    });

    return {
      examTypes,
      activeType,
      ocrLang,
      ocrAvailable,
      ocrLanguages,
      activeTypeLabel,
      exams,
      trashCount,
      loadingExams,
      isDragging,
      uploading,
      uploadPct,
      uploadStatusText,
      publishing,
      reviewDraft,
      showMarkdown,
      markdownText,
      clearingCache,
      activePageIdx,
      reparseMode,
      reparsingPage,
      reparseCurrentPage,
      reparseFresh,
      lowConfCount,
      cropTargetIdx,
      cropImgRef,
      cropBox,
      switchType,
      onDropFile,
      onFileSelected,
      parseMarkdown,
      clearPdfCache,
      startCrop,
      moveCrop,
      endCrop,
      jumpToQuestion,
      syncPreviewPage,
      addBlankQuestion,
      addSnapshotQuestion,
      mergeWithNext,
      splitQuestion,
      removeQuestion,
      publishExam,
      startExam,
      deleteExam,
      emptyTrash,
    };
  },
};
