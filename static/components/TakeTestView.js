/* Section 2: Take Test (PDF/Markdown Import, Review & Publish, Crop Tool & Test Library) */

const TakeTestView = {
  template: `
    <div>
      <ef-page-header
        title="Take Test"
        description="Upload a question paper PDF or Markdown and launch a timed mock."
        help-tip="Pick a duration, drop a PDF or paste Markdown, fix any flagged questions, and hit Start Test."
      >
        <template #actions>
          <ef-segmented
            :options="examTypes.map((t) => ({ id: t.key, label: t.label, icon: 'bi-stopwatch' }))"
            :model-value="activeType"
            aria-label="Exam duration type"
            @update:modelValue="switchType"
          />
        </template>
      </ef-page-header>

      <!-- Review & Fix Split Screen -->
      <div v-if="reviewDraft" class="ef-card mb-4">
        <div class="d-flex flex-wrap align-items-center gap-2 mb-3 pb-2 border-bottom small" aria-label="Import workflow progress">
          <span class="ef-chip ef-tone-success"><i class="bi bi-check-circle me-1" aria-hidden="true"></i>1. Uploaded</span>
          <i class="bi bi-chevron-right text-muted" aria-hidden="true"></i>
          <span class="ef-chip" :class="reviewStage !== 'full' ? 'ef-tone-accent' : 'ef-tone-success'">
            2. {{ reviewStage === 'triage' ? 'Triage Flagged' : reviewStage === 'align' ? 'Align Key' : 'Review Questions' }}
          </span>
          <i class="bi bi-chevron-right text-muted" aria-hidden="true"></i>
          <span class="ef-chip" :class="reviewStage === 'full' ? 'ef-tone-accent' : 'ef-tone-neutral'">3. Publish Test</span>
        </div>
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 pb-3 mb-3 border-bottom">
          <div>
            <h2 class="h4 mb-0">
              <template v-if="reviewStage === 'triage'">Step 1: Review Low-Confidence Questions</template>
              <template v-else-if="reviewStage === 'align'">Step 2: Align Answer Key</template>
              <template v-else>Review &amp; Fix Extracted Questions</template>
            </h2>
            <small class="text-muted" v-if="reviewStage === 'triage'">
              Showing only flagged questions &amp; unassigned text first ({{ pendingTriageCount }} pending · {{ fixedTriageCount }} fixed · {{ keptAsIsCount }} kept as-is).
            </small>
            <small class="text-muted" v-else-if="reviewStage === 'align'">
              Verify how the extracted answer key maps to your questions before applying. Nothing is applied until you click Apply.
            </small>
            <small class="text-muted" v-else>Verify options, crop diagrams/snapshots, or tag subjects before publishing.</small>
          </div>
          <div class="d-flex flex-wrap gap-2">
            <button
              v-if="duplicateNumberSet.size > 0 && reviewStage !== 'align'"
              type="button"
              id="autoRenumberBtn"
              class="btn btn-outline-primary btn-sm"
              @click="autoRenumberDuplicates"
            ><i class="bi bi-list-ol me-1"></i>Auto-Fix Duplicate #s</button>
            <template v-if="reviewStage === 'triage'">
              <button
                type="button"
                id="takeAllAsIsBtn"
                class="btn btn-ef-warn btn-sm"
                @click="keepAllLowConfAsIs"
              ><i class="bi bi-exclamation-triangle-fill me-1" aria-hidden="true"></i>Take All As-Is &amp; Continue</button>
              <button
                v-if="pendingTriageCount === 0 && unassignedBlocks.length === 0"
                type="button"
                id="continueFullReviewBtn"
                class="btn btn-ef-primary btn-sm"
                @click="advanceAfterTriage"
              >{{ (alignmentDraft.needsAlignment && !alignmentApplied) ? 'Continue to Align Key' : 'Continue to Full Review' }}</button>
              <button class="btn btn-outline-secondary btn-sm" @click="reviewDraft = null">Cancel</button>
            </template>
            <template v-else-if="reviewStage === 'align'">
              <button
                v-if="hadInitialLowConf || unassignedBlocks.length > 0"
                type="button"
                class="btn btn-outline-secondary btn-sm"
                @click="backToTriage"
              >&laquo; Back to Triage</button>
              <button type="button" id="skipAlignmentBtn" class="btn btn-outline-secondary btn-sm" @click="skipAlignment">Skip Key</button>
              <button
                type="button"
                id="applyAlignmentBtn"
                class="btn btn-ef-primary btn-sm"
                :disabled="!alignmentPreview || !alignmentPreview.strategy"
                @click="applyAlignmentAndContinue"
              ><i class="bi bi-check-lg me-1"></i>Apply Alignment</button>
              <button class="btn btn-outline-secondary btn-sm" @click="reviewDraft = null">Cancel</button>
            </template>
            <template v-else>
              <button
                v-if="hadInitialLowConf || lowConfCount > 0 || unassignedBlocks.length > 0"
                type="button"
                id="backToTriageBtn"
                class="btn btn-outline-secondary btn-sm"
                @click="backToTriage"
              ><i class="bi bi-funnel me-1"></i>Low-Conf Triage ({{ lowConfCount }})</button>
              <button
                v-if="alignmentDraft.entries.length > 0"
                type="button"
                id="openAlignFromFullBtn"
                class="btn btn-outline-secondary btn-sm"
                @click="reviewStage = 'align'"
              ><i class="bi bi-arrow-left-right me-1"></i>Align Key</button>
              <button v-if="reviewDraft.source === 'pdf' && reviewDraft.job_id" class="btn btn-outline-warning btn-sm" @click="reparseFresh" :disabled="uploading">
                <i class="bi bi-arrow-repeat me-1"></i>{{ uploading ? 'Re-parsing...' : 'Reparse PDF (skip cache)' }}
              </button>
              <button class="btn btn-outline-secondary btn-sm" @click="reviewDraft = null">Cancel</button>
              <button class="btn btn-ef-primary btn-sm" @click="publishExam" :disabled="publishing">
                <i class="bi bi-check-lg me-1"></i>{{ publishing ? 'Publishing...' : 'Publish Test (' + reviewDraft.questions.length + ' Qs)' }}
              </button>
            </template>
          </div>
        </div>

        <div v-if="reviewStage === 'triage'" id="lowConfTriageBanner" class="p-3 rounded border mb-3 ef-lowconf-note small" role="region" aria-label="Low-confidence triage summary">
          <div class="d-flex flex-wrap justify-content-between align-items-center gap-2">
            <div>
              <i class="bi bi-exclamation-triangle-fill me-1" aria-hidden="true"></i>
              <strong>{{ triageQuestions.length }} flagged question(s) need triage first</strong> out of {{ reviewDraft.questions.length }} parsed.
              Questions kept with <em>Take As-Is</em> remain in the test with a low-confidence warning badge.
            </div>
            <div class="d-flex gap-2 align-items-center">
              <span v-if="reviewDraft.coverage" id="coverageBadge" class="badge" :class="reviewDraft.coverage.below_threshold ? 'ef-badge-warn' : 'ef-badge-ok'">
                Coverage: {{ reviewDraft.coverage.overall_pct }}%
              </span>
              <span class="badge ef-badge-warn">{{ pendingTriageCount }} pending</span>
            </div>
          </div>
        </div>

        <div v-else-if="reviewStage === 'align' && alignmentPreview" id="alignSummaryBanner" class="alert py-2 small mb-3" :class="(alignmentPreview.missing_positions.length || alignmentPreview.bad_letter_positions.length || !alignmentPreview.strategy) ? 'alert-warning' : 'alert-info'">
          <i class="bi bi-arrow-left-right me-1" aria-hidden="true"></i>
          <strong>{{ alignmentPreview.summary }}</strong>
        </div>

        <!-- Validation Report Banner -->
        <div v-else-if="reviewDraft.validation_banner || reviewDraft.validation_report || reviewDraft.coverage" class="alert py-2 small d-flex flex-wrap justify-content-between align-items-center gap-2" :class="(reviewDraft.validation_report?.duplicate_numbers?.length || reviewDraft.validation_report?.missing_numbers?.length || reviewDraft.coverage?.below_threshold || (reviewDraft.validation_banner && !['Format V1 verified', 'Format V1.1 verified'].includes(reviewDraft.validation_banner))) ? 'alert-warning' : 'alert-info'">
          <div>
            <i class="bi bi-clipboard-check me-1"></i>
            <strong>{{ reviewDraft.validation_banner || reviewDraft.validation_report?.summary_banner || ('Parsed ' + reviewDraft.questions.length + ' questions') }}</strong>
            <span v-if="reviewDraft.coverage" id="coverageBadge" class="badge ms-2" :class="reviewDraft.coverage.below_threshold ? 'ef-badge-warn' : 'ef-badge-ok'">
              Coverage: {{ reviewDraft.coverage.overall_pct }}%
            </span>
            <span v-if="reviewDraft.cache_hit" class="badge bg-success ms-2">Instant Cache Hit</span>
            <span v-if="reviewDraft.has_answer_key" class="badge bg-primary ms-2">Answer Key Included</span>
          </div>
          <div v-if="reviewDraft.validation_report?.low_confidence_ids?.length" class="d-flex flex-wrap gap-1 align-items-center">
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
        <div v-if="reviewStage === 'full'" class="row g-2 mb-3">
          <div class="col-12 col-md-4">
            <label for="reviewExamTitle" class="form-label small fw-semibold">Test Title</label>
            <input id="reviewExamTitle" type="text" class="form-control form-control-sm" v-model="reviewDraft.title" />
          </div>
          <div class="col-6 col-md-2">
            <label for="reviewDurationMin" class="form-label small fw-semibold">Timer (min)</label>
            <input
              id="reviewDurationMin"
              type="number"
              min="1"
              max="600"
              step="1"
              class="form-control form-control-sm"
              v-model.number="reviewDraft.duration_min"
              @change="clampReviewTiming"
              title="Customize exam timer duration in minutes (1 to 600)"
            />
          </div>
          <div class="col-6 col-md-2">
            <label for="reviewMarksPos" class="form-label small fw-semibold">Marks (+)</label>
            <input id="reviewMarksPos" type="number" step="0.5" class="form-control form-control-sm" v-model.number="reviewDraft.marks_correct" />
          </div>
          <div class="col-6 col-md-2">
            <label for="reviewMarksNeg" class="form-label small fw-semibold">Negative (-)</label>
            <input id="reviewMarksNeg" type="number" step="0.25" class="form-control form-control-sm" v-model.number="reviewDraft.marks_negative" />
          </div>
          <div class="col-6 col-md-2">
            <label for="reviewSubmitUnlock" class="form-label small fw-semibold">Submit Unlock (min)</label>
            <input
              id="reviewSubmitUnlock"
              type="number"
              min="0"
              :max="reviewDraft.duration_min"
              class="form-control form-control-sm"
              v-model.number="reviewDraft.submit_unlock_minutes"
              @change="clampReviewTiming"
              title="Minutes before exam end when Submit unlocks (0 = always unlocked)"
            />
          </div>
          <div class="col-12 d-flex flex-wrap align-items-center justify-content-between gap-2 pt-1">
            <div class="d-flex flex-wrap align-items-center gap-3">
              <div class="form-check mb-0">
                <input class="form-check-input" type="checkbox" id="shufQ" v-model="reviewDraft.shuffle_questions" />
                <label class="form-check-label small" for="shufQ">Shuffle Qs</label>
              </div>
              <div class="form-check mb-0">
                <input class="form-check-input" type="checkbox" id="shufO" v-model="reviewDraft.shuffle_options" />
                <label class="form-check-label small" for="shufO">Shuffle Options</label>
              </div>
            </div>
            <span class="small text-muted">Custom timer: <strong>{{ reviewDraft.duration_min || 60 }} min</strong> (1–600 min)</span>
          </div>
          <div class="col-12">
            <div class="d-flex flex-wrap align-items-center gap-2 small bg-body-tertiary rounded p-2 border">
              <span class="fw-semibold text-muted me-1">Per-Type Overrides (optional):</span>
              <label for="typeTitaPos" class="mb-0">TITA +</label>
              <input id="typeTitaPos" type="number" step="0.5" min="0" class="form-control form-control-sm" style="width: 72px;" v-model="reviewDraft.type_marks.tita.correct" placeholder="Default" />
              <label for="typeTitaNeg" class="mb-0">TITA -</label>
              <input id="typeTitaNeg" type="number" step="0.25" min="0" class="form-control form-control-sm" style="width: 72px;" v-model="reviewDraft.type_marks.tita.negative" placeholder="0" />
              <label for="typeFillPos" class="mb-0 ms-2">Fill Blank +</label>
              <input id="typeFillPos" type="number" step="0.5" min="0" class="form-control form-control-sm" style="width: 72px;" v-model="reviewDraft.type_marks.fill_blank.correct" placeholder="Default" />
              <label for="typeFillNeg" class="mb-0">Fill Blank -</label>
              <input id="typeFillNeg" type="number" step="0.25" min="0" class="form-control form-control-sm" style="width: 72px;" v-model="reviewDraft.type_marks.fill_blank.negative" placeholder="0" />
            </div>
          </div>
        </div>

        <!-- Side-by-Side Split: PDF Page / Markdown Screenshot Cropper (Left) | Question Editor (Right) -->
        <div class="row g-3">
          <div class="col-lg-5">
            <div class="border rounded p-2 bg-body-tertiary" v-if="reviewDraft.page_images && reviewDraft.page_images.length > 0">
              <div class="d-flex flex-wrap justify-content-between align-items-center mb-2 gap-2">
                <span class="small fw-semibold">
                  Page {{ activePageIdx + 1 }} / {{ reviewDraft.page_images.length || 1 }}
                  <span v-if="cropTargetIdx !== null" class="badge bg-warning text-dark ms-1">Drag to Crop for Q{{ reviewDraft.questions[cropTargetIdx]?.number }}</span>
                </span>
                <div class="d-flex align-items-center gap-1">
                  <select class="form-select form-select-sm py-0" aria-label="Page re-parse mode" style="width: auto; font-size: 0.75rem;" v-model="reparseMode">
                    <option value="1col">1-Col</option>
                    <option value="2col">2-Col</option>
                    <option value="ocr">OCR</option>
                  </select>
                  <button
                    class="btn btn-secondary btn-sm py-0 px-2"
                    style="font-size: 0.75rem;"
                    :disabled="reparsingPage || !reviewDraft.job_id"
                    @click="reparseCurrentPage"
                  >{{ reparsingPage ? 'Re-parsing...' : 'Re-parse this page' }}</button>
                  <div class="btn-group btn-group-sm" v-if="reviewDraft.page_images.length > 1">
                    <button class="btn btn-outline-secondary" aria-label="Previous page" :disabled="activePageIdx <= 0" @click="activePageIdx--">&laquo;</button>
                    <button class="btn btn-outline-secondary" aria-label="Next page" :disabled="activePageIdx >= reviewDraft.page_images.length - 1" @click="activePageIdx++">&raquo;</button>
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
            <!-- Markdown / No-PDF Screenshot Studio & Live Question Preview -->
            <div v-else class="border rounded p-3 bg-body-tertiary">
              <div class="d-flex justify-content-between align-items-center mb-2 gap-2">
                <span class="small fw-semibold">
                  <i class="bi bi-image me-1 text-primary" aria-hidden="true"></i>Screenshot &amp; Figure Studio
                </span>
                <button type="button" id="reviewOpenShotBtn" class="btn btn-outline-primary btn-sm py-0 px-2" @click="openScreenshotModal(reviewShotIdx)">
                  <i class="bi bi-crop me-1" aria-hidden="true"></i>Attach / Crop Screenshot
                </button>
              </div>
              <div
                class="border rounded p-3 text-center bg-body mb-3 small"
                tabindex="0"
                @paste="onReviewShotPaste"
                @dragover.prevent
                @drop.prevent="onReviewShotDrop"
              >
                <div class="text-muted mb-2">
                  Paste screenshot (<kbd>Ctrl+V</kbd>) or drop an image to crop &amp; insert into Q{{ reviewDraft.questions[reviewShotIdx]?.number || 1 }}.
                </div>
                <div class="d-flex justify-content-center align-items-center gap-2 flex-wrap">
                  <label for="reviewShotTargetSel" class="visually-hidden">Target question for screenshot</label>
                  <select id="reviewShotTargetSel" class="form-select form-select-sm" style="width: auto;" v-model.number="reviewShotIdx">
                    <option v-for="(qq, qi) in reviewDraft.questions" :key="qi" :value="qi">
                      Target: Q{{ qq.number }}
                    </option>
                  </select>
                  <button type="button" class="btn btn-outline-secondary btn-sm" @click="openScreenshotModal(reviewShotIdx)">
                    Choose / Crop Image
                  </button>
                </div>
              </div>
              <div v-if="reviewDraft.questions[reviewShotIdx]" class="border rounded p-2 bg-body small">
                <div class="fw-semibold text-muted mb-1">Live Render · Q{{ reviewDraft.questions[reviewShotIdx].number }}</div>
                <ef-rich
                  :content="reviewDraft.questions[reviewShotIdx].text"
                  :content-format="reviewDraft.questions[reviewShotIdx].content_format || 'md'"
                  :question-id="'rev-side-' + reviewDraft.questions[reviewShotIdx].number"
                  :figures="reviewDraft.questions[reviewShotIdx].figures || []"
                  :show-missing-alt-warning="true"
                />
              </div>
            </div>
          </div>

          <div class="col-lg-7" style="max-height: 650px; overflow-y: auto;">
            <!-- Align Answer Key Panel (Step 2 when needed) -->
            <div v-if="reviewStage === 'align'" id="alignAnswerKeyPanel" class="border rounded p-3 mb-3">
              <div class="row g-2 align-items-end mb-3 small bg-body-tertiary p-2 rounded border">
                <div class="col-12 col-md-5">
                  <div class="fw-semibold mb-1">Alignment Strategy</div>
                  <div class="d-flex flex-wrap gap-3">
                    <div class="form-check">
                      <input class="form-check-input" type="radio" id="alignByNumber" value="BY_NUMBER" v-model="alignmentDraft.strategy" />
                      <label class="form-check-label" for="alignByNumber">By Printed # (BY_NUMBER)</label>
                    </div>
                    <div class="form-check">
                      <input class="form-check-input" type="radio" id="alignPositional" value="POSITIONAL" v-model="alignmentDraft.strategy" />
                      <label class="form-check-label" for="alignPositional">By Position 1..N (POSITIONAL)</label>
                    </div>
                  </div>
                </div>
                <div class="col-4 col-md-2">
                  <label for="alignGlobalShift" class="form-label mb-0 fw-semibold">Global Shift</label>
                  <input id="alignGlobalShift" type="number" class="form-control form-control-sm" v-model.number="alignmentDraft.globalShift" />
                </div>
                <div class="col-8 col-md-5 d-flex align-items-center justify-content-end gap-2">
                  <div class="form-check mb-0">
                    <input class="form-check-input" type="checkbox" id="alignProblemsOnly" v-model="alignmentDraft.problemsOnly" />
                    <label class="form-check-label" for="alignProblemsOnly">Problems only</label>
                  </div>
                </div>
                <div class="col-12 d-flex flex-wrap align-items-center gap-2 pt-2 border-top">
                  <span class="fw-semibold text-muted">Range shift:</span>
                  <label for="rngStart" class="visually-hidden">From position</label>
                  <input id="rngStart" type="number" min="1" class="form-control form-control-sm" style="width: 72px;" v-model.number="newRangeShift.start" placeholder="From" />
                  <span>to</span>
                  <label for="rngEnd" class="visually-hidden">To position</label>
                  <input id="rngEnd" type="number" min="1" class="form-control form-control-sm" style="width: 72px;" v-model.number="newRangeShift.end" placeholder="To" />
                  <span>shift</span>
                  <label for="rngDelta" class="visually-hidden">Shift offset</label>
                  <input id="rngDelta" type="number" class="form-control form-control-sm" style="width: 72px;" v-model.number="newRangeShift.shift" placeholder="+1" />
                  <button type="button" id="addRangeShiftBtn" class="btn btn-outline-secondary btn-sm" @click="addRangeShift">Add Range</button>
                  <span v-for="(rs, ri) in alignmentDraft.rangeShifts" :key="ri" class="badge bg-body-secondary text-body border d-inline-flex align-items-center gap-1">
                    pos {{ rs.start }}-{{ rs.end }}: {{ rs.shift >= 0 ? '+' + rs.shift : rs.shift }}
                    <button type="button" class="btn btn-link btn-sm p-0 lh-1 text-body text-decoration-none" :aria-label="'Remove range shift ' + (ri + 1)" @click="alignmentDraft.rangeShifts.splice(ri, 1)">&times;</button>
                  </span>
                </div>
              </div>

              <div class="table-responsive border rounded" style="max-height: 460px; overflow-y: auto;">
                <table class="table table-sm table-hover align-middle mb-0 small" aria-label="Answer key alignment table">
                  <thead>
                    <tr>
                      <th>Pos</th>
                      <th>Printed</th>
                      <th>Section</th>
                      <th>Stem</th>
                      <th>Proposed Key</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr
                      v-for="row in filteredAlignmentRows"
                      :key="row.position"
                      @click="syncPreviewPage({ page_number: row.page_number })"
                      style="cursor: pointer;"
                    >
                      <td class="fw-bold">{{ row.position }}</td>
                      <td>Q{{ row.source_number }}</td>
                      <td>{{ row.subject }}</td>
                      <td>{{ row.stem_preview }}</td>
                      <td style="width: 145px;">
                        <div class="input-group input-group-sm">
                          <input
                            type="text"
                            class="form-control"
                            :aria-label="'Proposed key for position ' + row.position"
                            :value="row.proposed_answer || ''"
                            @input="setAlignmentOverride(row.position, $event.target.value)"
                          />
                          <button
                            type="button"
                            class="btn btn-outline-secondary"
                            title="Mark entry missing"
                            :aria-label="'Mark key missing for position ' + row.position"
                            @click.stop="setAlignmentOverride(row.position, '')"
                          >&empty;</button>
                        </div>
                      </td>
                      <td>
                        <span class="badge" :class="row.status === 'ok' ? 'ef-badge-ok' : 'ef-badge-warn'">{{ row.status }}</span>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>

            <template v-else>
            <!-- Text I couldn't place Card (Part 3) -->
            <div v-if="reviewStage === 'triage' && unassignedBlocks.length > 0" id="unassignedTextCard" class="border border-warning rounded p-3 mb-3 bg-body-tertiary">
              <div class="d-flex justify-content-between align-items-center mb-2">
                <h3 class="h6 mb-0">
                  <i class="bi bi-question-diamond-fill me-1 text-warning-emphasis" aria-hidden="true"></i>
                  Text I couldn't place ({{ unassignedBlocks.length }})
                </h3>
                <span class="small text-muted">Attach to a question, make a new question, or ignore.</span>
              </div>
              <div v-for="(blk, bIdx) in unassignedBlocks" :key="blk.id || bIdx" class="border rounded p-2 mb-2 bg-body small">
                <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-1">
                  <span class="badge bg-body-secondary text-body border">Page {{ blk.page }} · x:{{ blk.x0 }}, y:{{ blk.y0 }} ({{ blk.char_count }} chars)</span>
                  <div class="d-flex flex-wrap align-items-center gap-1">
                    <select class="form-select form-select-sm" style="width: auto; max-width: 175px;" :aria-label="'Target question for unassigned block ' + (bIdx + 1)" v-model.number="blk._targetIdx">
                      <option v-for="(qq, qi) in reviewDraft.questions" :key="qi" :value="qi">
                        Pos {{ qi + 1 }} (Q{{ qq.source_number || qq.number }})
                      </option>
                    </select>
                    <button type="button" class="btn btn-outline-primary btn-sm py-0 px-2" @click="attachUnassignedBlock(bIdx)">Attach</button>
                    <button type="button" class="btn btn-outline-secondary btn-sm py-0 px-2" @click="makeQuestionFromUnassigned(bIdx)">Make New Q</button>
                    <button type="button" class="btn btn-outline-danger btn-sm py-0 px-2" @click="ignoreUnassignedBlock(bIdx)">Ignore</button>
                  </div>
                </div>
                <div class="text-body" style="white-space: pre-line;">{{ blk.text }}</div>
              </div>
            </div>

            <div class="d-flex justify-content-between align-items-center mb-2">
              <span class="small text-muted">
                <template v-if="reviewStage === 'triage'">Showing {{ displayedReviewItems.length }} low-confidence item(s) ({{ pendingTriageCount }} pending)</template>
                <template v-else>{{ lowConfCount }} low-confidence questions flagged (of {{ reviewDraft.questions.length }} total)</template>
              </span>
              <div class="d-flex gap-2" v-if="reviewStage === 'full'">
                <button class="btn btn-sm btn-outline-secondary" @click="addSnapshotQuestion">
                  <i class="bi bi-crop me-1"></i>New Snapshot Q
                </button>
                <button class="btn btn-sm btn-outline-primary" @click="addBlankQuestion">
                  <i class="bi bi-plus-lg me-1"></i>Add Question
                </button>
              </div>
            </div>

            <div v-if="reviewStage === 'triage' && displayedReviewItems.length === 0 && unassignedBlocks.length === 0" class="border rounded p-4 text-center text-muted mb-3">
              No flagged questions left to review.
              <div class="mt-2">
                <button type="button" class="btn btn-ef-primary btn-sm" @click="advanceAfterTriage">Continue</button>
              </div>
            </div>

            <div
              v-for="{ q, draftIdx: idx } in displayedReviewItems"
              :key="q._uid || q.id || ('q-' + q.number + '-' + idx)"
              :id="'review-q-' + q.number"
              class="border rounded p-3 mb-3"
              :class="q.low_confidence ? 'border-warning' : ''"
              @focusin="syncPreviewPage(q)"
            >
              <div class="d-flex flex-wrap justify-content-between align-items-center mb-2 gap-2">
                <div class="d-flex flex-wrap align-items-center gap-2">
                  <span class="badge ef-badge-accent">Q{{ q.number }}</span>
                  <span
                    v-if="q.source_number && q.source_number !== q.number"
                    class="badge bg-body-secondary text-body border"
                  >printed as Q{{ q.source_number }}</span>
                  <input
                    type="number"
                    min="1"
                    max="999"
                    class="form-control form-control-sm py-0 px-1 ef-mono"
                    style="width: 62px;"
                    :aria-label="'Edit number for Q' + q.number + ' item ' + (idx + 1)"
                    title="Question number"
                    v-model.number="q.number"
                  />
                  <span class="badge" :class="q.confidence >= 0.75 && !q.low_confidence ? 'ef-badge-ok' : 'ef-badge-warn'">
                    {{ Math.round((q.confidence ?? 1) * 100) }}% conf
                  </span>
                  <span v-if="q.source || q.year" class="badge bg-body-secondary text-body border">{{ q.source || q.year }}</span>
                  <span v-if="q.low_confidence" class="badge ef-badge-warn">
                    <i class="bi bi-exclamation-triangle-fill me-1" aria-hidden="true"></i>{{ q._triage_status === 'kept_as_is' ? 'Kept As-Is (Low Conf badge in test)' : 'Low Confidence' }}
                  </span>
                  <span v-else-if="q._triage_status === 'fixed'" class="badge ef-badge-ok">Fixed</span>
                  <span v-if="q.is_snapshot" class="badge ef-badge-info">Snapshot</span>
                </div>
                <div class="btn-group btn-group-sm">
                  <button
                    class="btn"
                    :class="cropTargetIdx === idx ? 'btn-warning' : 'btn-outline-secondary'"
                    @click="openQuestionCrop(idx)"
                    :title="reviewDraft.page_images && reviewDraft.page_images.length ? 'Draw rectangle on PDF page to crop image' : 'Attach or crop a screenshot for this question'"
                    :aria-label="'Crop diagram for question ' + q.number"
                  >
                    <i class="bi bi-crop" aria-hidden="true"></i>
                  </button>
                  <button class="btn btn-outline-secondary" v-if="reviewStage === 'full' && idx < reviewDraft.questions.length - 1" @click="mergeWithNext(idx)">Merge</button>
                  <button class="btn btn-outline-secondary" v-if="reviewStage === 'full'" @click="splitQuestion(idx)">Split</button>
                  <button class="btn btn-outline-danger" :aria-label="'Remove question ' + q.number" @click="removeQuestion(idx)"><i class="bi bi-trash" aria-hidden="true"></i></button>
                </div>
              </div>

              <div v-if="q.low_confidence && q.parse_warnings && q.parse_warnings.length" class="p-2 rounded border mb-2 small ef-lowconf-note">
                <strong class="me-1"><i class="bi bi-exclamation-triangle-fill me-1" aria-hidden="true"></i>Parser issues:</strong>
                <span>{{ q.parse_warnings.join(' · ') }}</span>
              </div>

              <div v-if="q.low_confidence || q._triage_status === 'fixed' || q._triage_status === 'kept_as_is'" class="d-flex flex-wrap gap-2 mb-2">
                <button
                  v-if="q.low_confidence"
                  type="button"
                  class="btn btn-success btn-sm py-0 px-2 ef-triage-fix-btn"
                  @click="markQuestionFixed(q)"
                ><i class="bi bi-check-lg me-1" aria-hidden="true"></i>Mark Fixed</button>
                <button
                  v-if="q.low_confidence && q._triage_status !== 'kept_as_is'"
                  type="button"
                  class="btn btn-ef-warn btn-sm py-0 px-2 ef-triage-keep-btn"
                  @click="keepQuestionAsIs(q)"
                ><i class="bi bi-exclamation-triangle-fill me-1" aria-hidden="true"></i>Take As-Is</button>
                <button
                  v-if="!q.low_confidence"
                  type="button"
                  class="btn btn-outline-secondary btn-sm py-0 px-2"
                  @click="keepQuestionAsIs(q)"
                >Flag Low-Confidence Again</button>
                <button
                  v-if="reviewStage === 'triage'"
                  type="button"
                  class="btn btn-outline-danger btn-sm py-0 px-2 ef-triage-del-btn"
                  @click="removeQuestion(idx)"
                ><i class="bi bi-trash me-1" aria-hidden="true"></i>Delete</button>
              </div>

              <div class="row g-2 mb-2">
                <div class="col-4">
                  <select class="form-select form-select-sm" :aria-label="'Question ' + q.number + ' type'" v-model="q.question_type" @change="onQuestionTypeChange(q)">
                    <option value="single_correct">Single Correct</option>
                    <option value="multiple_correct">Multiple Correct</option>
                    <option value="tita">TITA (Typed Answer)</option>
                    <option value="true_false">True / False</option>
                    <option value="assertion_reason">Assertion-Reason</option>
                    <option value="match_following">Match Following</option>
                    <option value="passage">Passage</option>
                    <option value="fill_blank">Fill Blank</option>
                    <option value="short_answer">Short Answer (Written)</option>
                    <option value="long_answer">Long Answer (Written)</option>
                  </select>
                </div>
                <div class="col-3">
                  <input type="text" class="form-control form-control-sm" :aria-label="'Question ' + q.number + ' subject'" v-model="q.subject" placeholder="Subject" />
                </div>
                <div class="col-3">
                  <input type="text" class="form-control form-control-sm" :aria-label="'Question ' + q.number + ' topic'" v-model="q.topic" placeholder="Topic" />
                </div>
                <div class="col-2">
                  <select class="form-select form-select-sm" :aria-label="'Question ' + q.number + ' difficulty'" v-model="q.difficulty">
                    <option :value="null">Diff</option>
                    <option value="Easy">Easy</option>
                    <option value="Medium">Medium</option>
                    <option value="Hard">Hard</option>
                  </select>
                </div>
              </div>

              <div class="row g-2 mb-2 align-items-center">
                <div class="col-4 col-sm-3">
                  <select class="form-select form-select-sm" :aria-label="'Question ' + q.number + ' content format'" v-model="q.content_format">
                    <option value="plain">Plain text</option>
                    <option value="md">STEM Markdown</option>
                  </select>
                </div>
                <div class="col-8 col-sm-4">
                  <input type="text" class="form-control form-control-sm" :aria-label="'Question ' + q.number + ' topic path'" v-model="q.topic_path" placeholder="Topic path (e.g. DL / CNN / Pooling)" />
                </div>
                <div class="col-6 col-sm-3">
                  <input type="text" class="form-control form-control-sm" :aria-label="'Question ' + q.number + ' tags'" v-model="q._tagsText" placeholder="Tags (comma-sep)" />
                </div>
                <div class="col-6 col-sm-2 d-flex gap-1 justify-content-end">
                  <button type="button" class="btn btn-outline-primary btn-sm py-0 px-2 w-100" @click="q._preview = !q._preview">
                    {{ q._preview ? 'Hide' : 'Preview' }}
                  </button>
                </div>
              </div>

              <div v-if="reviewGroupFor(q)" class="alert alert-light border small py-2 px-3 mb-2" data-testid="review-shared-context">
                <div class="fw-semibold mb-1">{{ reviewGroupFor(q).title || 'Shared Context / Passage / Dataset' }}</div>
                <ef-rich
                  :content="reviewGroupFor(q).content || ''"
                  :content-format="reviewGroupFor(q).content_format || 'md'"
                  :figures="reviewGroupFor(q).figures || []"
                  :question-id="'rev-grp-' + (reviewGroupFor(q).group_id || reviewGroupFor(q).id || q.id)"
                  scope="group"
                />
              </div>

              <textarea class="form-control form-control-sm mb-2" rows="2" :aria-label="'Question ' + q.number + ' text'" v-model="q.text" placeholder="Question text"></textarea>
              <div v-if="q._preview" class="p-2 mb-2 rounded border bg-body-tertiary">
                <div class="small fw-semibold text-muted mb-1">Rich Preview ({{ q.content_format || 'plain' }})</div>
                <ef-rich :content="q.text" :content-format="q.content_format || 'plain'" :question-id="q._uid || q.number" :figures="q.figures || []" :show-missing-alt-warning="true" />
              </div>

              <div v-if="q.image_path" class="mb-2">
                <ef-asset
                  :asset-key="q.image_asset_key || ''"
                  :src="'/uploads/' + q.image_path"
                  :sha256="q.image_sha256 || ''"
                  :storage="q.image_storage || 'server'"
                  :exam-id="null"
                  :exam-title="reviewDraft.title"
                  :question-id="null"
                  alt="Question diagram"
                  img-class="img-thumbnail"
                  img-style="max-height: 120px;"
                />
              </div>

              <div v-if="!isTypedQ(q)" class="mb-2">
                <div class="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-2">
                  <div class="d-flex flex-wrap align-items-center gap-1">
                    <span class="small text-muted me-1">Options ({{ optionKeys(q).length }}):</span>
                    <div class="btn-group btn-group-sm" role="group" :aria-label="'Set option count for question ' + q.number">
                      <button
                        v-for="cnt in [2, 3, 4, 5, 6, 7, 8, 9, 10]"
                        :key="cnt"
                        type="button"
                        class="btn px-2 py-0"
                        :class="optionKeys(q).length === cnt ? 'btn-ef-primary' : 'btn-outline-secondary'"
                        @click="setOptionCount(q, cnt)"
                      >{{ cnt }}</button>
                    </div>
                  </div>
                  <div class="d-flex gap-1">
                    <button
                      type="button"
                      class="btn btn-outline-secondary btn-sm py-0 px-2"
                      :disabled="optionKeys(q).length >= 10"
                      @click="addOption(q)"
                    >+ Add Option</button>
                    <button
                      type="button"
                      class="btn btn-outline-secondary btn-sm py-0 px-2"
                      @click="convertToTrueFalse(q)"
                    >Convert to True/False</button>
                  </div>
                </div>
                <div class="row g-2">
                  <div class="col-md-6" v-for="(opt, optIdx) in optionKeys(q)" :key="opt">
                    <div class="input-group input-group-sm">
                      <span class="input-group-text fw-bold">{{ opt }}</span>
                      <input type="text" class="form-control" :aria-label="'Question ' + q.number + ' option ' + opt" v-model="q.options[opt]" />
                      <button
                        type="button"
                        class="btn btn-outline-secondary"
                        :disabled="optIdx === 0"
                        :aria-label="'Move option ' + opt + ' up for question ' + q.number"
                        title="Move up"
                        @click="moveOption(q, optIdx, -1)"
                      >&uarr;</button>
                      <button
                        type="button"
                        class="btn btn-outline-secondary"
                        :disabled="optIdx === optionKeys(q).length - 1"
                        :aria-label="'Move option ' + opt + ' down for question ' + q.number"
                        title="Move down"
                        @click="moveOption(q, optIdx, 1)"
                      >&darr;</button>
                      <button
                        type="button"
                        class="btn btn-outline-danger"
                        :disabled="optionKeys(q).length <= 2"
                        :aria-label="'Remove option ' + opt + ' from question ' + q.number"
                        title="Remove option"
                        @click="removeOption(q, optIdx)"
                      >&times;</button>
                    </div>
                  </div>
                </div>
              </div>
              <div v-else-if="isWrittenQ(q)" class="mb-2"></div>
              <div v-else class="mb-2 p-2 rounded bg-body-tertiary border">
                <div class="row g-2 align-items-center">
                  <div class="col-6 col-sm-3">
                    <select class="form-select form-select-sm" :aria-label="'Question ' + q.number + ' answer kind'" v-model="q.answer_kind">
                      <option value="text">Text Answer</option>
                      <option value="number">Number Answer</option>
                      <option value="tuple">Tuple / Shape</option>
                      <option value="set">Unordered Set</option>
                      <option value="matrix">Matrix</option>
                    </select>
                  </div>
                  <div class="col-6 col-sm-3">
                    <div class="input-group input-group-sm">
                      <span class="input-group-text">Blanks</span>
                      <input type="number" min="1" max="20" class="form-control" :aria-label="'Question ' + q.number + ' blank count'" v-model.number="q.blank_count" />
                    </div>
                  </div>
                  <div class="col-6 col-sm-3" v-if="q.answer_kind === 'number'">
                    <div class="input-group input-group-sm">
                      <span class="input-group-text">&plusmn;Abs</span>
                      <input type="number" step="any" min="0" class="form-control" :aria-label="'Question ' + q.number + ' absolute tolerance'" v-model.number="q.abs_tol" />
                    </div>
                  </div>
                  <div class="col-6 col-sm-3" v-if="q.answer_kind === 'number'">
                    <div class="input-group input-group-sm">
                      <span class="input-group-text">Rel</span>
                      <input type="number" step="any" min="0" max="1" class="form-control" :aria-label="'Question ' + q.number + ' relative tolerance'" v-model.number="q.rel_tol" />
                    </div>
                  </div>
                </div>
                <div class="mt-2 pt-2 border-top d-flex flex-wrap align-items-center gap-1" v-if="q.correct_option || typedAlternatives(q).length">
                  <span class="small text-muted me-1">Accepted Alternatives:</span>
                  <template v-for="(grp, bIdx) in typedAlternatives(q)" :key="bIdx">
                    <span v-for="(alt, aIdx) in grp" :key="bIdx + '-' + aIdx" class="badge bg-body-secondary text-body border d-inline-flex align-items-center gap-1">
                      <span v-if="typedAlternatives(q).length > 1" class="fw-normal">B{{ bIdx + 1 }}:</span>{{ alt }}
                      <button
                        v-if="grp.length > 1"
                        type="button"
                        class="btn btn-link btn-sm p-0 lh-1 text-body text-decoration-none fw-bold"
                        style="font-size: 0.85rem;"
                        :aria-label="'Remove alternative ' + alt + ' from Q' + q.number"
                        @click="removeTypedAlternative(q, bIdx, aIdx)"
                      >&times;</button>
                    </span>
                  </template>
                  <div class="input-group input-group-sm ms-auto" style="max-width: 210px;">
                    <input
                      type="text"
                      class="form-control"
                      :aria-label="'Add alternative answer for Q' + q.number"
                      v-model="q._altDraft"
                      placeholder="+ Alt for Blank 1"
                      @keydown.enter.prevent="addTypedAlternative(q, 0)"
                    />
                    <button type="button" class="btn btn-outline-secondary" @click="addTypedAlternative(q, 0)">+ Alt</button>
                  </div>
                </div>
              </div>

              <div v-if="isWrittenQ(q)" class="mb-2 p-2 rounded bg-body-tertiary border">
                <div class="row g-2 mb-2">
                  <div class="col-6">
                    <div class="input-group input-group-sm">
                      <span class="input-group-text">Min words</span>
                      <input type="number" min="0" max="5000" class="form-control" :aria-label="'Question ' + q.number + ' minimum words'" v-model.number="q.word_min" />
                    </div>
                  </div>
                  <div class="col-6">
                    <div class="input-group input-group-sm">
                      <span class="input-group-text">Max words</span>
                      <input type="number" min="0" max="10000" class="form-control" :aria-label="'Question ' + q.number + ' maximum words'" v-model.number="q.word_max" />
                    </div>
                  </div>
                </div>
                <label class="form-label small text-muted mb-1">Model Answer (Markdown/LaTeX)</label>
                <textarea class="form-control form-control-sm" rows="2" :aria-label="'Question ' + q.number + ' model answer'" v-model="q.model_answer" placeholder="Model answer & key points for self-review"></textarea>
              </div>
              <div class="d-flex flex-wrap align-items-center justify-content-between gap-2">
                <div class="d-flex flex-wrap align-items-center gap-2" v-if="!isWrittenQ(q)">
                  <span class="small text-muted">Answer:</span>
                  <input
                    v-if="isTypedQ(q)"
                    type="text"
                    class="form-control form-control-sm"
                    :aria-label="'Question ' + q.number + ' correct answer'"
                    style="min-width: 240px; max-width: 340px;"
                    v-model="q.correct_option"
                    placeholder="e.g. 42, 3.5 ±0.1, 0.75 | 3/4, or b1 ;; b2 | alt"
                  />
                  <div v-else class="btn-group btn-group-sm flex-wrap" role="group" :aria-label="'Correct answer choices for question ' + q.number">
                    <button
                      v-for="opt in optionKeys(q)"
                      :key="opt"
                      type="button"
                      class="btn"
                      :class="isReviewAnswerSelected(q, opt) ? 'btn-success' : 'btn-outline-secondary'"
                      @click="toggleReviewAnswer(q, opt)"
                    >{{ opt }}</button>
                  </div>
                </div>
                <div class="d-flex align-items-center gap-1">
                  <span class="small text-muted">Marks:</span>
                  <input type="number" step="0.5" min="0" class="form-control form-control-sm" style="width: 68px;" :aria-label="'Question ' + q.number + ' positive marks override'" v-model="q.marks_correct" placeholder="+" />
                  <input type="number" step="0.25" min="0" class="form-control form-control-sm" style="width: 68px;" :aria-label="'Question ' + q.number + ' negative marks override'" v-model="q.marks_negative" placeholder="-" />
                </div>
              </div>
            </div>
            </template>
          </div>
        </div>
      </div>

      <!-- PDF Upload Zone -->
      <div v-else class="ef-card mb-4">
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
          <div>
            <h2 class="h5 mb-1">Create a test from questions</h2>
            <p class="text-muted small mb-0">
              {{ markdownImportEnabled ? 'Upload a PDF or paste Markdown with numbered questions and A–J options. Each import starts a fresh review draft.' : 'Upload a question paper PDF (A–J, Format V1/V1.1, or general layout). Each import starts a fresh review draft.' }}
            </p>
          </div>
          <div class="d-flex flex-wrap gap-2">
            <a
              id="downloadSamplePdfBtn"
              class="btn btn-ef-primary btn-sm"
              href="/api/import/sample-pdf"
              download="ExamForge_Sample_V1_1_All_Types.pdf"
              title="Download structured Format V1.1 sample PDF with MCQ, MSQ, TITA, Numerical, and Fill-in-the-Blank examples"
            >
              <i class="bi bi-file-earmark-pdf me-1" aria-hidden="true"></i>Download Sample PDF
            </a>
            <a
              id="downloadAiPromptBtn"
              class="btn btn-outline-secondary btn-sm"
              href="/api/import/generator-prompt"
              download="ExamForge_AI_Formatter_Prompt_V1_1.txt"
              title="Download PDF / plain AI prompt template (Markdown V1.2 & PDF V1.1 prompts are also inside Format studio -> AI prompt)"
            >
              <i class="bi bi-robot me-1" aria-hidden="true"></i>AI Formatter Prompt
            </a>
            <button class="btn btn-outline-secondary btn-sm" @click="clearPdfCache" :disabled="clearingCache">
              <i class="bi bi-arrow-counterclockwise me-1"></i>{{ clearingCache ? 'Clearing...' : 'Clear PDF cache' }}
            </button>
            <button v-if="markdownImportEnabled" class="btn btn-outline-primary btn-sm" @click="showMarkdown = !showMarkdown">
              <i class="bi bi-markdown me-1"></i>{{ showMarkdown ? 'Use PDF upload' : 'Paste Markdown' }}
            </button>
          </div>
        </div>
        <div v-if="markdownImportEnabled && showMarkdown" class="mb-3">
          <div class="row g-3 align-items-start">
            <div class="col-12 col-xl-6">
              <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-1">
                <label for="markdownQuestions" class="form-label small fw-semibold mb-0">Markdown / JSON / Zip / Notebook</label>
                <div class="d-flex flex-wrap gap-1 align-items-center">
                  <input ref="mdFileInput" type="file" accept=".md,.markdown,.txt,.zip,.json,.ipynb" class="d-none" @change="onMarkdownFileSelected" />
                  <button type="button" class="btn btn-outline-secondary btn-sm py-0 px-2" @click="$refs.mdFileInput.click()">
                    <i class="bi bi-upload me-1" aria-hidden="true"></i>Upload file
                  </button>
                  <button type="button" id="mdAddScreenshotBtn" class="btn btn-outline-primary btn-sm py-0 px-2" @click="openScreenshotModal(null)" title="Paste, upload, or crop a screenshot into Markdown">
                    <i class="bi bi-image me-1" aria-hidden="true"></i>+ Screenshot
                  </button>
                  <button type="button" id="tidyMarkdownBtn" class="btn btn-outline-secondary btn-sm py-0 px-2" @click="tidyMarkdownInput" :disabled="!markdownText.trim()" title="Clean LLM fences, spacing, group tags, and option dividers to match the ExamForge parser">
                    <i class="bi bi-magic me-1" aria-hidden="true"></i>Tidy Paste
                  </button>
                  <button type="button" class="btn btn-outline-secondary btn-sm py-0 px-2 d-xl-none" @click="formatPanelOpen = !formatPanelOpen" :aria-expanded="formatPanelOpen ? 'true' : 'false'">
                    <i class="bi bi-stars me-1" aria-hidden="true"></i>{{ formatPanelOpen ? 'Hide guide' : 'Format studio' }}
                  </button>
                </div>
              </div>
              <textarea ref="mdTextareaRef" id="markdownQuestions" class="form-control font-monospace" rows="16" maxlength="2097152"
                @paste="onMdEditorPaste"
                @dragover.prevent
                @drop.prevent="onMdFileDrop"
                v-model="markdownText" placeholder="FORMAT: V1.2&#10;EXAM TITLE: ML Practice&#10;&#10;## Deep Learning&#10;Q1. Question with math $L(\theta)$? {type=mcq difficulty=Medium}&#10;A) Option A&#10;B) Option B&#10;C) Option C&#10;D) Option D&#10;&#10;S1. Answer: A. Explanation"></textarea>
              <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mt-2">
                <small class="text-muted">Supports .md, .txt, .zip (md + images/), .json (V1.2), .ipynb up to 2 MB. Paste (<kbd>Ctrl+V</kbd>) or drop screenshots to crop &amp; embed.</small>
                <button class="btn btn-ef-primary btn-sm" @click="parseMarkdown" :disabled="uploading || !markdownText.trim()">
                  {{ uploading ? 'Parsing...' : 'Parse Markdown' }}
                </button>
              </div>
            </div>
            <div class="col-12 col-xl-6" :class="{ 'd-none d-xl-block': !formatPanelOpen }">
              <format-panel
                :markdown-text="markdownText"
                @insert-snippet="insertMdSnippet"
                @load-sample="loadMdSample"
                @jump-line="jumpToMdLine"
                @open-screenshot="openScreenshotModal(null)"
                @tidy-markdown="tidyMarkdownInput"
              />
            </div>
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
          <h2 class="h5 mb-1">Upload {{ activeTypeLabel }} Question Paper (PDF)</h2>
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
      <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
        <h2 class="h5 mb-0">{{ activeTypeLabel }} Test Library</h2>
        <div class="d-flex align-items-center gap-2 flex-wrap">
          <label for="examSearchInput" class="visually-hidden">Search tests</label>
          <input
            id="examSearchInput"
            type="search"
            aria-label="Search tests"
            class="form-control form-control-sm ef-touch-target"
            style="width: 200px;"
            placeholder="Search tests..."
            v-model="examSearch"
          />
          <select id="examSortSelect" aria-label="Sort tests by date" class="form-select form-select-sm ef-touch-target" style="width: auto;" v-model="examSort" @change="loadExams">
            <option value="newest">Newest first</option>
            <option value="oldest">Oldest first</option>
          </select>
          <button v-if="trashCount > 0" class="btn btn-sm btn-outline-danger" @click="emptyTrash">
            <i class="bi bi-trash3 me-1"></i>Empty Trash ({{ trashCount }})
          </button>
          <span class="text-muted small">{{ sortedExams.length }} test{{ sortedExams.length === 1 ? '' : 's' }}</span>
        </div>
      </div>

      <div v-if="loadingExams" class="row g-3">
        <div class="col-md-6 col-xl-4" v-for="i in 3" :key="i">
          <div class="ef-card"><ef-skeleton :lines="3" height="22px" /></div>
        </div>
      </div>

      <div v-else-if="exams.length === 0" class="ef-card">
        <ef-empty-state
          kind="exams"
          :title="'No ' + activeTypeLabel + ' tests yet'"
          :description="'Upload a PDF above or paste Markdown to create your first ' + activeTypeLabel + ' mock test.'"
        />
      </div>

      <div v-else-if="sortedExams.length === 0" class="ef-card">
        <p class="small text-muted mb-0">No {{ activeTypeLabel }} tests match "{{ examSearch }}".</p>
      </div>

      <div v-else class="row g-3">
        <div class="col-md-6 col-xl-4" v-for="exam in sortedExams" :key="exam.id">
          <div class="ef-card h-100 d-flex flex-column justify-content-between">
            <div>
              <div class="d-flex justify-content-between align-items-start gap-2 mb-2">
                <h3 class="h5 mb-0">{{ exam.title }}</h3>
                <span class="badge ef-badge-accent">{{ exam.type }}</span>
              </div>
              <div class="d-flex flex-wrap gap-3 small text-muted mb-3">
                <span v-if="exam.created_at"><i class="bi bi-calendar3 me-1" aria-hidden="true"></i>{{ formatExamDate(exam.created_at) }}</span>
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
            <div class="d-flex gap-2 align-items-center">
              <button class="btn btn-ef-primary btn-sm flex-grow-1" @click="startExam(exam)">
                <i class="bi bi-play-fill me-1"></i>{{ exam.in_progress_attempt_id ? 'Resume Test' : 'Start Test' }}
              </button>
              <a class="btn btn-outline-secondary btn-sm" :href="'/api/exams/' + exam.id + '/export.md'" title="Export as Markdown" :aria-label="'Export ' + exam.title + ' .md'">.md</a>
              <a class="btn btn-outline-secondary btn-sm" :href="'/api/exams/' + exam.id + '/export.json'" title="Export as JSON" :aria-label="'Export ' + exam.title + ' .json'">.json</a>
              <button class="btn btn-outline-danger btn-sm" @click="deleteExam(exam.id)" title="Delete test" :aria-label="'Delete ' + exam.title">
                <i class="bi bi-trash"></i>
              </button>
            </div>
          </div>
        </div>
      </div>
      <!-- Screenshot & Interactive Cropper Modal for Markdown / Review -->
      <ef-modal
        :open="mdShotModalOpen"
        :title="mdShotTargetIdx !== null && reviewDraft ? ('Attach Screenshot to Q' + (reviewDraft.questions[mdShotTargetIdx]?.number || 1)) : 'Screenshot & Crop Inserter'"
        size="lg"
        @close="closeScreenshotModal"
      >
        <div
          class="d-flex flex-column gap-3"
          @paste="onShotModalPaste"
          @dragover.prevent
          @drop.prevent="onShotModalDrop"
        >
          <div class="d-flex flex-wrap align-items-center justify-content-between gap-2">
            <div class="d-flex flex-wrap align-items-center gap-2">
              <input ref="mdShotFileInput" type="file" accept="image/png,image/jpeg,image/webp" class="d-none" @change="onShotFilePicked" />
              <button type="button" id="mdShotPickFileBtn" class="btn btn-outline-primary btn-sm" @click="$refs.mdShotFileInput.click()">
                <i class="bi bi-folder2-open me-1" aria-hidden="true"></i>Choose Image File
              </button>
              <button v-if="mdShotImgUrl && mdCropBox.width > 10" type="button" class="btn btn-outline-secondary btn-sm" @click="resetMdCrop">
                Reset Crop
              </button>
            </div>
            <span class="small text-muted">
              Tip: Press <kbd>Ctrl+V</kbd> / <kbd>Cmd+V</kbd> anywhere here to paste a clipboard screenshot, then drag on the image to crop.
            </span>
          </div>

          <div v-if="mdShotImgUrl" class="border rounded p-2 bg-body-tertiary text-center overflow-auto" style="max-height: 360px;">
            <div
              class="position-relative d-inline-block"
              style="touch-action: none; user-select: none;"
              @pointerdown="startMdCrop"
              @pointermove="moveMdCrop"
              @pointerup="endMdCrop"
              @pointercancel="endMdCrop"
            >
              <img
                ref="mdCropImgRef"
                :src="mdShotImgUrl"
                class="img-fluid rounded border"
                style="max-height: 320px;"
                draggable="false"
                alt="Screenshot crop preview"
              />
              <div
                v-if="mdCropBox.width > 4 && mdCropBox.height > 4"
                class="position-absolute border border-2 border-primary bg-primary bg-opacity-25"
                :style="{ left: mdCropBox.left + 'px', top: mdCropBox.top + 'px', width: mdCropBox.width + 'px', height: mdCropBox.height + 'px', pointerEvents: 'none' }"
              ></div>
            </div>
            <div class="small text-muted mt-1" v-if="mdCropBox.width > 10">
              Crop region selected ({{ Math.round(mdCropBox.width) }} &times; {{ Math.round(mdCropBox.height) }} px display)
            </div>
            <div class="small text-muted mt-1" v-else>
              Drag a rectangle on the image to crop, or insert the full screenshot.
            </div>
          </div>
          <div v-else class="ef-dropzone py-4 text-center" @click="$refs.mdShotFileInput.click()" role="button" tabindex="0">
            <i class="bi bi-camera fs-2 d-block mb-1" style="color: var(--ef-accent);" aria-hidden="true"></i>
            <div class="fw-semibold small">Paste a screenshot (<kbd>Ctrl+V</kbd>), drop PNG/JPG/WebP, or click to pick</div>
          </div>

          <div class="row g-2">
            <div class="col-sm-6">
              <label for="mdShotAltInput" class="form-label small fw-semibold mb-1">Alt text (accessibility description)</label>
              <input id="mdShotAltInput" type="text" class="form-control form-control-sm" v-model="mdShotAlt" placeholder="e.g. Sentence diagram or graph" maxlength="160" />
            </div>
            <div class="col-sm-6">
              <label for="mdShotCaptionInput" class="form-label small fw-semibold mb-1">Caption (optional)</label>
              <input id="mdShotCaptionInput" type="text" class="form-control form-control-sm" v-model="mdShotCaption" placeholder="Shown below figure" maxlength="160" />
            </div>
          </div>

          <div class="d-flex justify-content-end gap-2 pt-2 border-top">
            <button type="button" class="btn btn-outline-secondary btn-sm" @click="closeScreenshotModal">Cancel</button>
            <button
              type="button"
              id="mdShotConfirmBtn"
              class="btn btn-ef-primary btn-sm"
              :disabled="!mdShotImgUrl || mdShotUploading"
              @click="confirmInsertScreenshot"
            >
              <i class="bi bi-check-lg me-1" aria-hidden="true"></i>{{ mdShotUploading ? 'Uploading...' : (mdShotTargetIdx !== null ? 'Attach Screenshot' : 'Insert into Markdown') }}
            </button>
          </div>
        </div>
      </ef-modal>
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
    const examSearch = ref("");
    const examSort = ref("newest");
    const trashCount = ref(0);
    const loadingExams = ref(true);
    const isDragging = ref(false);
    const uploading = ref(false);
    const uploadPct = ref(20);
    const uploadStatusText = ref("Uploading PDF...");
    const publishing = ref(false);
    const reviewDraft = ref(null);
    const reviewStage = ref("full");
    const hadInitialLowConf = ref(false);
    const unassignedBlocks = ref([]);
    const alignmentApplied = ref(true);
    const alignmentDraft = reactive({
      needsAlignment: false,
      entries: [],
      strategy: "BY_NUMBER",
      globalShift: 0,
      rangeShifts: [],
      overrides: {},
      problemsOnly: false,
    });
    const newRangeShift = reactive({ start: 1, end: 1, shift: 1 });
    const markdownImportEnabled = ref(false);
    const showMarkdown = ref(false);
    const markdownText = ref("");
    const mdTextareaRef = ref(null);
    const formatPanelOpen = ref(false);
    const clearingCache = ref(false);
    const activePageIdx = ref(0);
    const reparseMode = ref("1col");
    const reparsingPage = ref(false);

    // Manual crop state
    const cropTargetIdx = ref(null);
    const cropImgRef = ref(null);
    const cropBox = reactive({ active: false, startX: 0, startY: 0, left: 0, top: 0, width: 0, height: 0 });
    // Markdown / universal screenshot cropper state
    const reviewShotIdx = ref(0);
    const mdShotModalOpen = ref(false);
    const mdShotTargetIdx = ref(null);
    const mdShotFileInput = ref(null);
    const mdShotImgUrl = ref("");
    const mdShotAlt = ref("Diagram screenshot");
    const mdShotCaption = ref("");
    const mdShotUploading = ref(false);
    const mdCropImgRef = ref(null);
    const mdCropBox = reactive({ active: false, startX: 0, startY: 0, left: 0, top: 0, width: 0, height: 0 });

    const activeTypeLabel = computed(() => {
      const found = examTypes.find((t) => t.key === activeType.value);
      return found ? found.label : "1 Hour Test";
    });

    const sortedExams = computed(() => {
      const q = examSearch.value.trim().toLowerCase();
      const base = q
        ? exams.value.filter((ex) => `${ex.title || ""} ${ex.source || ""} ${ex.type || ""} ${formatExamDate(ex.created_at)}`.toLowerCase().includes(q))
        : exams.value;
      const dir = examSort.value === "oldest" ? 1 : -1;
      return [...base].sort((a, b) => {
        const ta = Date.parse(a.created_at || "") || 0;
        const tb = Date.parse(b.created_at || "") || 0;
        if (ta !== tb) return (ta - tb) * dir;
        return ((Number(a.id) || 0) - (Number(b.id) || 0)) * dir;
      });
    });

    function formatExamDate(isoStr) {
      if (!isoStr) return "";
      const dt = new Date(isoStr);
      if (Number.isNaN(dt.getTime())) return "";
      try {
        return new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric", year: "numeric" }).format(dt);
      } catch (_) {
        return isoStr.slice(0, 10);
      }
    }

    const lowConfCount = computed(() => {
      if (!reviewDraft.value) return 0;
      return reviewDraft.value.questions.filter((q) => q.low_confidence).length;
    });

    const triageQuestions = computed(() => {
      if (!reviewDraft.value) return [];
      return reviewDraft.value.questions.filter(
        (q) => q.low_confidence || q._triage_status === "fixed" || q._triage_status === "kept_as_is"
      );
    });

    const pendingTriageCount = computed(() => {
      if (!reviewDraft.value) return 0;
      return reviewDraft.value.questions.filter((q) => q._triage_status === "pending").length;
    });

    const fixedTriageCount = computed(() => {
      if (!reviewDraft.value) return 0;
      return reviewDraft.value.questions.filter((q) => q._triage_status === "fixed").length;
    });

    const keptAsIsCount = computed(() => {
      if (!reviewDraft.value) return 0;
      return reviewDraft.value.questions.filter((q) => q.low_confidence && q._triage_status === "kept_as_is").length;
    });

    const duplicateNumberSet = computed(() => {
      const dups = new Set();
      if (!reviewDraft.value) return dups;
      const seen = new Set();
      for (const q of reviewDraft.value.questions) {
        const num = Number(q.number);
        if (seen.has(num)) dups.add(num);
        else seen.add(num);
      }
      return dups;
    });

    const displayedReviewItems = computed(() => {
      if (!reviewDraft.value) return [];
      const items = reviewDraft.value.questions.map((q, draftIdx) => ({ q, draftIdx }));
      if (reviewStage.value === "triage") {
        return items.filter(
          ({ q }) => q.low_confidence || q._triage_status === "fixed" || q._triage_status === "kept_as_is"
        );
      }
      return items;
    });

    const alignmentPreview = computed(() => {
      if (!reviewDraft.value) return null;
      const qs = reviewDraft.value.questions || [];
      const entries = alignmentDraft.entries || [];
      const keyByNum = {};
      for (const e of entries) {
        keyByNum[Number(e.key_num)] = e.raw_answer;
      }
      const effStrat = alignmentDraft.strategy || null;
      const rows = qs.map((q, idx) => {
        const pos = idx + 1;
        const printed = Number(q.source_number ?? q.number ?? pos);
        let effShift = Number(alignmentDraft.globalShift || 0);
        for (const rs of alignmentDraft.rangeShifts || []) {
          if (pos >= Number(rs.start || 0) && pos <= Number(rs.end || 0)) {
            effShift += Number(rs.shift || 0);
          }
        }
        const ovKey = String(pos);
        let rawAns = null;
        if (Object.prototype.hasOwnProperty.call(alignmentDraft.overrides, ovKey)) {
          rawAns = alignmentDraft.overrides[ovKey] || null;
        } else if (effStrat) {
          const base = effStrat === "POSITIONAL" ? pos : printed;
          rawAns = keyByNum[base + effShift] || null;
        }
        let status = "ok";
        if (!rawAns || !String(rawAns).trim()) {
          rawAns = null;
          status = "no key";
        } else if (!isTypedQ(q)) {
          const opts = q.options || {};
          const vis = new Set(Object.keys(opts).filter((k) => String(opts[k] || "").trim()));
          const upper = String(rawAns).trim().toUpperCase();
          const letters = upper.includes(",") ? upper.split(",").map((s) => s.trim()) : [upper];
          if (vis.size === 0 || letters.some((l) => !vis.has(l))) {
            status = "letter not in options";
          }
        }
        const cleanStem = String(q.text || "").replace(/\s+/g, " ").trim().slice(0, 80);
        return {
          position: pos,
          source_number: printed,
          subject: q.subject || "General",
          stem_preview: cleanStem,
          proposed_answer: rawAns,
          status,
          page_number: q.page_number || 1,
        };
      });
      const total = rows.length;
      const covered = rows.filter((r) => r.status !== "no key").length;
      const missingRows = rows.filter((r) => r.status === "no key");
      const badRows = rows.filter((r) => r.status === "letter not in options");
      let summary = `Key covers ${covered} of ${total} questions; all aligned.`;
      if (!effStrat && entries.length > 0) {
        summary = `Choose BY_NUMBER or POSITIONAL before applying ${entries.length} key entries to ${total} questions.`;
      } else if (missingRows.length === 1) {
        const mr = missingRows[0];
        summary = `Key covers ${covered} of ${total} questions; position ${mr.position} (printed Q${mr.source_number}) has no key.`;
      } else if (missingRows.length > 1) {
        const prev = missingRows.slice(0, 4).map((r) => `${r.position} (Q${r.source_number})`).join(", ");
        summary = `Key covers ${covered} of ${total} questions; positions ${prev} have no key.`;
      }
      if (badRows.length > 0) {
        summary += ` ${badRows.length} answer(s) outside visible options.`;
      }
      return {
        strategy: effStrat,
        question_count: total,
        covered_count: covered,
        missing_positions: missingRows.map((r) => r.position),
        bad_letter_positions: badRows.map((r) => r.position),
        summary,
        rows,
      };
    });

    const filteredAlignmentRows = computed(() => {
      const rows = alignmentPreview.value?.rows || [];
      if (alignmentDraft.problemsOnly) {
        return rows.filter((r) => r.status !== "ok");
      }
      return rows;
    });

    async function loadExams() {
      const uid = store.user?.id;
      const cacheKey = `exams:${activeType.value}:${examSort.value}`;
      let usedSwr = false;
      if (uid && typeof localDb !== "undefined" && localDb.getSwrCache) {
        const cached = await localDb.getSwrCache(uid, cacheKey);
        if (cached && Array.isArray(cached.exams)) {
          exams.value = cached.exams;
          trashCount.value = cached.trash_count || 0;
          loadingExams.value = false;
          usedSwr = true;
        }
      }
      if (!usedSwr) loadingExams.value = true;
      try {
        const res = await api.get(`/api/exams?type=${activeType.value}&sort=${examSort.value}`);
        exams.value = res.exams || [];
        trashCount.value = res.trash_count || 0;
        if (uid && typeof localDb !== "undefined" && localDb.setSwrCache) {
          localDb.setSwrCache(uid, cacheKey, res).catch(() => {});
        }
      } catch (err) {
        if (!usedSwr) store.toast(err.message, "error");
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
      const defaultDur = examTypes.find((t) => t.key === targetType)?.duration || 60;
      const metaDur = meta && meta.duration_min != null ? Number(meta.duration_min) : NaN;
      const dur = Number.isFinite(metaDur) && metaDur >= 1 && metaDur <= 600 ? Math.round(metaDur) : defaultDur;
      let defaultByType = {};
      try {
        defaultByType = JSON.parse(store.settings.marks_by_type || "{}");
      } catch (_) {}
      reviewDraft.value = {
        job_id: res.job_id || null,
        _assets: Array.isArray(res.assets) ? res.assets : [],
        title: (meta && meta.title) ? meta.title : fileName.replace(/\.pdf$/i, "").replace(/[_-]+/g, " "),
        type: targetType,
        duration_min: dur,
        marks_correct: (meta && meta.marks_correct != null) ? Number(meta.marks_correct) : parseFloat(store.settings.marks_correct || "4"),
        marks_negative: (meta && meta.marks_negative != null) ? Number(meta.marks_negative) : parseFloat(store.settings.marks_negative || "0"),
        submit_unlock_minutes: Math.min(
          dur,
          Math.max(
            0,
            (meta && meta.submit_unlock_minutes != null)
              ? Number(meta.submit_unlock_minutes)
              : parseInt(store.settings.default_submit_unlock_minutes ?? "10", 10)
          )
        ),
        shuffle_questions: store.settings.shuffle_questions === "true",
        shuffle_options: store.settings.shuffle_options === "true",
        source: res.source === "markdown" ? "markdown" : "pdf",
        pdf_filename: res.filename,
        page_images: res.page_images || [],
        warnings: res.warnings || [],
        validation_report: res.validation_report || null,
        validation_banner: res.validation_banner || null,
        has_answer_key: Boolean(res.has_answer_key),
        groups: Array.isArray(res.groups) ? res.groups : [],
        cache_hit: Boolean(res.cache_hit),
        coverage: res.coverage || null,
        key_meta: res.key_alignment ? {
          strategy: res.key_alignment.strategy,
          raw_entries: res.key_entries || res.key_alignment.key_entries || [],
          unverified: Boolean(res.has_answer_key),
          summary: res.key_alignment.summary,
        } : {},
        type_marks: {
          tita: {
            correct: defaultByType?.tita?.correct ?? "",
            negative: defaultByType?.tita?.negative ?? "",
          },
          fill_blank: {
            correct: defaultByType?.fill_blank?.correct ?? "",
            negative: defaultByType?.fill_blank?.negative ?? "",
          },
        },
        questions: (res.questions || []).map((q, i) => {
          const qt = q.question_type === "numerical" ? "tita" : (q.question_type || "single_correct");
          const isLow = Boolean(q.low_confidence ?? (typeof q.confidence === "number" && q.confidence < 0.7));
          const warnList = Array.isArray(q.parse_warnings)
            ? [...q.parse_warnings]
            : (Array.isArray(q.warnings) ? [...q.warnings] : []);
          const needsAlignGate = Boolean(res.key_alignment?.needs_alignment);
          return Object.assign(
            {
              _uid: `q_${Date.now()}_${i}_${Math.random().toString(36).slice(2, 6)}`,
              answer_kind: q.answer_kind || (q.question_type === "numerical" ? "number" : "text"),
              abs_tol: q.abs_tol ?? 0,
              rel_tol: q.rel_tol ?? 0,
              blank_count: q.blank_count || 1,
              accepted_answers: Array.isArray(q.accepted_answers) ? q.accepted_answers : [],
              marks_correct: q.marks_correct ?? "",
              marks_negative: q.marks_negative ?? "",
              content_format: q.content_format || (res.source === "markdown" ? "md" : "plain"),
              topic_path: q.topic_path || "",
              _tagsText: Array.isArray(q.tags) ? q.tags.join(", ") : "",
              model_answer: q.model_answer || "",
              rubric: Array.isArray(q.rubric) ? q.rubric : [],
              word_min: q.word_min ?? null,
              word_max: q.word_max ?? null,
              figures: Array.isArray(q.figures) ? q.figures : [],
              _preview: false,
            },
            q,
            {
              question_type: qt,
              source_number: q.source_number ?? q.number,
              correct_option: needsAlignGate ? null : q.correct_option,
              low_confidence: isLow,
              parse_warnings: warnList,
              _triage_status: isLow ? "pending" : "clean",
            }
          );
        }),
      };
      unassignedBlocks.value = (res.unassigned_blocks || []).map((blk) => ({ ...blk, _targetIdx: 0 }));
      const ka = res.key_alignment || {};
      const entries = res.key_entries || ka.key_entries || [];
      alignmentDraft.needsAlignment = Boolean(ka.needs_alignment && entries.length > 0);
      alignmentDraft.entries = entries;
      alignmentDraft.strategy = ka.recommended_strategy || ka.strategy || null;
      alignmentDraft.globalShift = 0;
      alignmentDraft.rangeShifts = [];
      Object.keys(alignmentDraft.overrides).forEach((k) => delete alignmentDraft.overrides[k]);
      alignmentDraft.problemsOnly = false;
      alignmentApplied.value = !alignmentDraft.needsAlignment;

      const firstLow = reviewDraft.value.questions.find((q) => q.low_confidence);
      const hasTriageWork = Boolean(firstLow) || unassignedBlocks.value.length > 0;
      hadInitialLowConf.value = hasTriageWork;
      if (hasTriageWork) {
        reviewStage.value = "triage";
      } else if (alignmentDraft.needsAlignment) {
        reviewStage.value = "align";
      } else {
        reviewStage.value = "full";
      }
      activePageIdx.value = firstLow && firstLow.page_number
        ? Math.min(firstLow.page_number - 1, Math.max(0, reviewDraft.value.page_images.length - 1))
        : 0;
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

    async function onMarkdownFileSelected(e) {
      const f = e.target.files?.[0];
      e.target.value = "";
      if (!f) return;
      if (f.size > 2 * 1024 * 1024) {
        store.toast("File exceeds the 2 MB limit.", "error");
        return;
      }
      const lower = f.name.toLowerCase();
      if (lower.endsWith(".md") || lower.endsWith(".markdown") || lower.endsWith(".txt")) {
        markdownText.value = await f.text();
        store.toast(`Loaded ${f.name} into the Markdown box.`, "info");
        return;
      }
      if (lower.endsWith(".zip") || lower.endsWith(".json") || lower.endsWith(".ipynb")) {
        uploading.value = true;
        uploadStatusText.value = `Importing ${f.name}...`;
        try {
          const fd = new FormData();
          fd.append("source", "markdown");
          fd.append("exam_type", activeType.value);
          fd.append("file", f);
          const res = await api.upload("/api/import", fd);
          openReviewFromResult(res, res.exam_meta?.title || f.name);
          showMarkdown.value = false;
        } catch (err) {
          store.toast(err.message || "Could not import file.", "error");
        } finally {
          uploading.value = false;
        }
        return;
      }
      store.toast("Unsupported file type. Use .md, .txt, .zip, .json, or .ipynb.", "error");
    }

    function insertMdSnippet(code) {
      const ta = mdTextareaRef.value;
      const cur = markdownText.value || "";
      if (!ta || typeof ta.selectionStart !== "number") {
        markdownText.value = cur + (cur && !cur.endsWith("\n") ? "\n\n" : "") + code;
        return;
      }
      const start = ta.selectionStart;
      const end = ta.selectionEnd;
      markdownText.value = cur.slice(0, start) + code + cur.slice(end);
      Vue.nextTick(() => {
        ta.focus();
        const pos = start + code.length;
        ta.setSelectionRange(pos, pos);
      });
    }

    function loadMdSample(sampleMd) {
      markdownText.value = sampleMd || "";
      store.toast("Sample loaded into the Markdown box.", "info");
    }

    function tidyMarkdownInput() {
      let text = String(markdownText.value || "");
      if (!text.trim()) return;
      // 1. Strip BOM, zero-width chars, and normalize line endings
      text = text.replace(/^\uFEFF/, "").replace(/[\u200B-\u200D\u2060]/g, "").replace(/\r\n?/g, "\n");
      // 2. Unwrap single outer ```markdown / ```md / ``` code block when user pastes LLM wrapper verbatim
      const outerMatch = text.match(/^\s*```(?:markdown|md)?\s*\n([\s\S]*?)\n```\s*$/i);
      if (outerMatch) {
        text = outerMatch[1];
      }
      const lines = text.split("\n");
      const out = [];
      let inCodeFence = false;
      for (let i = 0; i < lines.length; i++) {
        let ln = lines[i];
        const trimmed = ln.trim();
        if (/^```/.test(trimmed)) {
          inCodeFence = !inCodeFence;
          out.push(ln);
          continue;
        }
        if (inCodeFence) {
          out.push(ln);
          continue;
        }
        // Normalize "::: group ..." -> ":::group ..."
        ln = ln.replace(/^(\s*):::\s+group\b/i, "$1:::group");
        // Drop stray horizontal rules directly after an option line (prevents trailing divider attachment)
        if (/^(?:---+|\*\*\*+|===+)\s*$/.test(trimmed)) {
          const prevNonEmpty = [...out].reverse().find((p) => p.trim() !== "") || "";
          if (/^(?:[-*]\s+)?(?:\*{1,2})?(?:\([A-Ja-j]\)|[A-Ja-j]\s*[).:])\s*/.test(prevNonEmpty.trim())) {
            continue;
          }
        }
        out.push(ln);
      }
      markdownText.value = out.join("\n").replace(/\n{3,}/g, "\n\n").trim() + "\n";
      store.toast("Formatted Markdown to match the ExamForge parser.", "success");
    }

    function jumpToMdLine(lineNum) {
      const ta = mdTextareaRef.value;
      const text = markdownText.value || "";
      if (!ta || !lineNum) return;
      const lines = text.split("\n");
      const targetIdx = Math.max(0, Math.min(lines.length - 1, Number(lineNum) - 1));
      let start = 0;
      for (let i = 0; i < targetIdx; i++) start += lines[i].length + 1;
      const end = start + lines[targetIdx].length;
      ta.focus();
      ta.setSelectionRange(start, end);
      const ratio = lines.length > 0 ? targetIdx / lines.length : 0;
      ta.scrollTop = Math.max(0, ta.scrollHeight * ratio - 60);
    }

    function _loadShotBlob(blobOrFile) {
      if (!blobOrFile) return;
      if (mdShotImgUrl.value && mdShotImgUrl.value.startsWith("blob:")) {
        try { URL.revokeObjectURL(mdShotImgUrl.value); } catch (_) {}
      }
      mdShotImgUrl.value = URL.createObjectURL(blobOrFile);
      resetMdCrop();
    }

    function resetMdCrop() {
      mdCropBox.active = false;
      mdCropBox.left = 0;
      mdCropBox.top = 0;
      mdCropBox.width = 0;
      mdCropBox.height = 0;
    }

    function openScreenshotModal(targetIdx = null) {
      mdShotTargetIdx.value = targetIdx;
      mdShotAlt.value = targetIdx !== null && reviewDraft.value?.questions?.[targetIdx]
        ? `Figure for Q${reviewDraft.value.questions[targetIdx].number}`
        : "Diagram screenshot";
      mdShotCaption.value = "";
      mdShotModalOpen.value = true;
    }

    function closeScreenshotModal() {
      mdShotModalOpen.value = false;
      if (mdShotImgUrl.value && mdShotImgUrl.value.startsWith("blob:")) {
        try { URL.revokeObjectURL(mdShotImgUrl.value); } catch (_) {}
      }
      mdShotImgUrl.value = "";
      resetMdCrop();
    }

    function openQuestionCrop(idx) {
      reviewShotIdx.value = idx;
      if (reviewDraft.value?.page_images && reviewDraft.value.page_images.length > 0) {
        cropTargetIdx.value = cropTargetIdx.value === idx ? null : idx;
      } else {
        openScreenshotModal(idx);
      }
    }

    function _extractImageFromTransfer(dt) {
      const files = Array.from(dt?.files || []);
      const imgFile = files.find((f) => /^image\/(png|jpeg|webp)$/i.test(f.type) || /\.(png|jpe?g|webp)$/i.test(f.name || ""));
      if (imgFile) return imgFile;
      const items = Array.from(dt?.items || []);
      for (const it of items) {
        if (it.kind === "file" && /^image\/(png|jpeg|webp)$/i.test(it.type)) {
          return it.getAsFile();
        }
      }
      return null;
    }

    function onMdEditorPaste(e) {
      const img = _extractImageFromTransfer(e.clipboardData);
      if (img) {
        e.preventDefault();
        openScreenshotModal(null);
        _loadShotBlob(img);
      }
    }

    async function onMdFileDrop(e) {
      const img = _extractImageFromTransfer(e.dataTransfer);
      if (img) {
        openScreenshotModal(null);
        _loadShotBlob(img);
        return;
      }
      const f = e.dataTransfer?.files?.[0];
      if (f) {
        await onMarkdownFileSelected({ target: { files: [f], value: "" } });
      }
    }

    function onReviewShotPaste(e) {
      const img = _extractImageFromTransfer(e.clipboardData);
      if (img) {
        e.preventDefault();
        openScreenshotModal(reviewShotIdx.value);
        _loadShotBlob(img);
      }
    }

    function onReviewShotDrop(e) {
      const img = _extractImageFromTransfer(e.dataTransfer);
      if (img) {
        openScreenshotModal(reviewShotIdx.value);
        _loadShotBlob(img);
      }
    }

    function onShotModalPaste(e) {
      const img = _extractImageFromTransfer(e.clipboardData);
      if (img) {
        e.preventDefault();
        _loadShotBlob(img);
      }
    }

    function onShotModalDrop(e) {
      const img = _extractImageFromTransfer(e.dataTransfer);
      if (img) _loadShotBlob(img);
    }

    function onShotFilePicked(e) {
      const f = e.target.files?.[0];
      e.target.value = "";
      if (f) _loadShotBlob(f);
    }

    function startMdCrop(e) {
      if (!mdCropImgRef.value) return;
      const rect = mdCropImgRef.value.getBoundingClientRect();
      mdCropBox.active = true;
      mdCropBox.startX = e.clientX - rect.left;
      mdCropBox.startY = e.clientY - rect.top;
      mdCropBox.left = mdCropBox.startX;
      mdCropBox.top = mdCropBox.startY;
      mdCropBox.width = 0;
      mdCropBox.height = 0;
    }

    function moveMdCrop(e) {
      if (!mdCropBox.active || !mdCropImgRef.value) return;
      const rect = mdCropImgRef.value.getBoundingClientRect();
      const curX = Math.max(0, Math.min(rect.width, e.clientX - rect.left));
      const curY = Math.max(0, Math.min(rect.height, e.clientY - rect.top));
      mdCropBox.left = Math.min(mdCropBox.startX, curX);
      mdCropBox.top = Math.min(mdCropBox.startY, curY);
      mdCropBox.width = Math.abs(curX - mdCropBox.startX);
      mdCropBox.height = Math.abs(curY - mdCropBox.startY);
    }

    function endMdCrop() {
      mdCropBox.active = false;
    }

    async function confirmInsertScreenshot() {
      if (!mdCropImgRef.value || !mdShotImgUrl.value) return;
      mdShotUploading.value = true;
      try {
        const imgEl = mdCropImgRef.value;
        const rect = imgEl.getBoundingClientRect();
        const natW = imgEl.naturalWidth || rect.width || 640;
        const natH = imgEl.naturalHeight || rect.height || 360;
        const useCrop = mdCropBox.width >= 12 && mdCropBox.height >= 12 && rect.width > 0 && rect.height > 0;
        const sx = useCrop ? Math.max(0, Math.round((mdCropBox.left / rect.width) * natW)) : 0;
        const sy = useCrop ? Math.max(0, Math.round((mdCropBox.top / rect.height) * natH)) : 0;
        const sw = useCrop ? Math.max(10, Math.min(natW - sx, Math.round((mdCropBox.width / rect.width) * natW))) : natW;
        const sh = useCrop ? Math.max(10, Math.min(natH - sy, Math.round((mdCropBox.height / rect.height) * natH))) : natH;

        const canvas = document.createElement("canvas");
        canvas.width = sw;
        canvas.height = sh;
        const ctx2d = canvas.getContext("2d");
        ctx2d.drawImage(imgEl, sx, sy, sw, sh, 0, 0, sw, sh);

        const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
        if (!blob) throw new Error("Could not encode cropped screenshot.");

        const fd = new FormData();
        fd.append("kind", "diagram");
        fd.append("file", blob, `screenshot_${Date.now()}.png`);
        const upRes = await api.upload("/api/assets/upload", fd);
        const assetKey = upRes.asset_key;
        if (assetKey && typeof localDb !== "undefined" && localDb.putLocalBlob && localDb.isAvailable && localDb.isAvailable() && store.user?.id) {
          try {
            await localDb.putLocalBlob({
              userId: store.user.id,
              assetKey,
              blob,
              mimeType: "image/png",
              sha256: upRes.asset?.sha256 || "",
              kind: "diagram",
            });
          } catch (_) {}
        }

        const safeAlt = String(mdShotAlt.value || "Diagram screenshot").replace(/[\[\]]/g, "").trim() || "Diagram screenshot";
        const safeCap = String(mdShotCaption.value || "").replace(/"/g, "'").trim();
        const mdFig = safeCap
          ? `\n![${safeAlt}](fig:${assetKey} "${safeCap}")\n`
          : `\n![${safeAlt}](fig:${assetKey})\n`;

        if (mdShotTargetIdx.value !== null && reviewDraft.value?.questions?.[mdShotTargetIdx.value]) {
          const targetQ = reviewDraft.value.questions[mdShotTargetIdx.value];
          targetQ.text = (String(targetQ.text || "").trim() + mdFig).trim();
          targetQ.content_format = "md";
          targetQ.figures = Array.isArray(targetQ.figures) ? targetQ.figures : [];
          targetQ.figures.push({ asset_key: assetKey, alt: safeAlt, caption: safeCap, scope: "stem" });
          targetQ._preview = true;
          store.toast(`Attached screenshot to Q${targetQ.number}.`, "success");
        } else {
          insertMdSnippet(mdFig);
          store.toast("Screenshot cropped and inserted into Markdown.", "success");
        }
        closeScreenshotModal();
      } catch (err) {
        store.toast(err.message || "Could not upload screenshot.", "error");
      } finally {
        mdShotUploading.value = false;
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
        q.image_asset_key = res.asset_key || "";
        q.image_sha256 = res.sha256 || "";
        q.is_snapshot = true;
        if (res.asset_key && Array.isArray(reviewDraft.value._assets)) {
          reviewDraft.value._assets.push({
            asset_key: res.asset_key,
            rel_path: res.image_path,
            url: res.url || ("/uploads/" + res.image_path),
            sha256: res.sha256,
            byte_size: res.byte_size,
            kind: "diagram",
          });
        }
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
        _uid: `blank_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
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
        _uid: `blank_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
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

    function advanceAfterTriage() {
      if (alignmentDraft.needsAlignment && !alignmentApplied.value) {
        reviewStage.value = "align";
        store.toast("Triage done. Align answer key before publishing.", "info");
      } else {
        reviewStage.value = "full";
        store.toast("Low-confidence triage complete. Now showing full exam review.", "info");
      }
    }

    function _maybeAdvanceTriage() {
      if (reviewStage.value === "triage" && pendingTriageCount.value === 0 && unassignedBlocks.value.length === 0) {
        advanceAfterTriage();
      }
    }

    function markQuestionFixed(q) {
      if (!q) return;
      q.low_confidence = false;
      q.confidence = 1.0;
      q.parse_warnings = [];
      q._triage_status = "fixed";
      _maybeAdvanceTriage();
    }

    function keepQuestionAsIs(q) {
      if (!q) return;
      q.low_confidence = true;
      q._triage_status = "kept_as_is";
      _maybeAdvanceTriage();
    }

    function keepAllLowConfAsIs() {
      if (!reviewDraft.value) return;
      for (const q of reviewDraft.value.questions) {
        if (q.low_confidence && q._triage_status === "pending") {
          q._triage_status = "kept_as_is";
        }
      }
      advanceAfterTriage();
    }

    function backToTriage() {
      reviewStage.value = "triage";
    }

    function autoRenumberDuplicates() {
      if (!reviewDraft.value) return;
      const qs = reviewDraft.value.questions;
      for (let i = 0; i < qs.length; i++) {
        const item = qs[i];
        const orig = Number(item.source_number ?? item.number) || (i + 1);
        item.source_number = orig;
        item.number = i + 1;
        if (Array.isArray(item.parse_warnings)) {
          item.parse_warnings = item.parse_warnings.filter((w) => !/duplicate question number/i.test(w));
        }
      }
      store.toast(`Renumbered all ${qs.length} questions sequentially 1..${qs.length}.`, "success");
    }

    function attachUnassignedBlock(bIdx) {
      const blk = unassignedBlocks.value[bIdx];
      if (!blk || !reviewDraft.value) return;
      const q = reviewDraft.value.questions[Number(blk._targetIdx || 0)];
      if (q) {
        q.text = q.text ? (q.text + "\n" + blk.text) : blk.text;
        store.toast(`Attached block from page ${blk.page} to Q${q.number}.`, "success");
      }
      unassignedBlocks.value.splice(bIdx, 1);
      _maybeAdvanceTriage();
    }

    function makeQuestionFromUnassigned(bIdx) {
      const blk = unassignedBlocks.value[bIdx];
      if (!blk || !reviewDraft.value) return;
      const qs = reviewDraft.value.questions;
      const nextNum = qs.length + 1;
      qs.push({
        _uid: `unq_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
        number: nextNum,
        source_number: nextNum,
        question_type: "single_correct",
        text: blk.text,
        options: { A: "", B: "", C: "", D: "" },
        correct_option: null,
        subject: "General",
        topic: "General",
        page_number: blk.page || 1,
        confidence: 0.7,
        low_confidence: true,
        parse_warnings: ["Created from unassigned text block"],
        _triage_status: "kept_as_is",
      });
      unassignedBlocks.value.splice(bIdx, 1);
      store.toast(`Created Q${nextNum} from unassigned block.`, "success");
      _maybeAdvanceTriage();
    }

    function ignoreUnassignedBlock(bIdx) {
      unassignedBlocks.value.splice(bIdx, 1);
      _maybeAdvanceTriage();
    }

    function addRangeShift() {
      const s = Number(newRangeShift.start || 1);
      const e = Number(newRangeShift.end || s);
      const sh = Number(newRangeShift.shift || 0);
      if (e < s || sh === 0) return;
      alignmentDraft.rangeShifts.push({ start: s, end: e, shift: sh });
    }

    function setAlignmentOverride(pos, val) {
      alignmentDraft.overrides[String(pos)] = String(val || "").trim();
    }

    function applyAlignmentAndContinue() {
      if (!reviewDraft.value || !alignmentPreview.value) return;
      const rows = alignmentPreview.value.rows || [];
      const qs = reviewDraft.value.questions;
      for (let i = 0; i < qs.length; i++) {
        const q = qs[i];
        const row = rows[i];
        if (!row) continue;
        q.source_number = q.source_number ?? q.number;
        q.number = i + 1;
        q.correct_option = row.proposed_answer || null;
        q.answer_source = q.correct_option ? "pdf_unverified" : "manual";
        if (Array.isArray(q.parse_warnings)) {
          q.parse_warnings = q.parse_warnings.filter((w) => !/duplicate question number/i.test(w));
        }
      }
      reviewDraft.value.key_meta = {
        strategy: alignmentPreview.value.strategy,
        raw_entries: alignmentDraft.entries,
        unverified: true,
        summary: alignmentPreview.value.summary,
      };
      alignmentApplied.value = true;
      reviewStage.value = "full";
      store.toast(alignmentPreview.value.summary, "success");
    }

    function skipAlignment() {
      alignmentApplied.value = true;
      reviewStage.value = "full";
    }

    function removeQuestion(idx) {
      reviewDraft.value.questions.splice(idx, 1);
      _maybeAdvanceTriage();
    }

    const OPTION_LETTERS = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"];
    const TYPED_QTYPES = new Set(["numerical", "tita", "fill_blank"]);
    const WRITTEN_QTYPES = new Set(["short_answer", "long_answer"]);

    function isTypedQ(q) {
      return Boolean(q && TYPED_QTYPES.has(q.question_type));
    }

    function isWrittenQ(q) {
      return Boolean(q && WRITTEN_QTYPES.has(q.question_type));
    }

    function typedAlternatives(q) {
      if (!q || !isTypedQ(q)) return [];
      const raw = String(q.correct_option || "").trim();
      if (!raw) return [];
      const body = raw.replace(/\s*(?:±|\+\/-)\s*[+-]?\d+(?:\.\d+)?%?\s*$/u, "").trim();
      if (!body) return [];
      return body
        .split(/\s*;;\s*/)
        .map((blk) => blk.split(/\s*\|\s*/).map((s) => s.trim()).filter(Boolean))
        .filter((g) => g.length > 0);
    }

    function _writeTypedAlternatives(q, groups) {
      const raw = String(q.correct_option || "").trim();
      const tolMatch = raw.match(/\s*((?:±|\+\/-)\s*[+-]?\d+(?:\.\d+)?%?)\s*$/u);
      const body = groups.filter((g) => g.length > 0).map((g) => g.join(" | ")).join(" ;; ");
      q.correct_option = tolMatch && body ? `${body} ${tolMatch[1]}` : body;
    }

    function addTypedAlternative(q, blankIdx = 0) {
      const val = String(q._altDraft || "").trim();
      if (!val) return;
      const groups = typedAlternatives(q);
      while (groups.length <= blankIdx) groups.push([]);
      if (!groups[blankIdx].includes(val)) groups[blankIdx].push(val);
      _writeTypedAlternatives(q, groups);
      q._altDraft = "";
    }

    function removeTypedAlternative(q, blankIdx, altIdx) {
      const groups = typedAlternatives(q);
      if (!groups[blankIdx] || groups[blankIdx].length <= 1) return;
      groups[blankIdx].splice(altIdx, 1);
      _writeTypedAlternatives(q, groups);
    }

    function onQuestionTypeChange(q) {
      if (!q) return;
      if (q.question_type === "numerical") q.question_type = "tita";
      if (isTypedQ(q)) {
        q.options = {};
        if (!q.answer_kind) q.answer_kind = "text";
        if (!q.blank_count || Number(q.blank_count) < 1) q.blank_count = 1;
        if (q.abs_tol == null) q.abs_tol = 0;
        if (q.rel_tol == null) q.rel_tol = 0;
      } else {
        const keys = optionKeys(q);
        if (keys.length < 2) {
          q.options = { A: "", B: "", C: "", D: "" };
        }
        if (q.question_type === "true_false") {
          q.options = { A: "True", B: "False" };
        }
      }
    }

    function optionKeys(q) {
      if (!q || !q.options) return [];
      return Object.keys(q.options)
        .filter((k) => OPTION_LETTERS.includes(k))
        .sort((a, b) => OPTION_LETTERS.indexOf(a) - OPTION_LETTERS.indexOf(b));
    }

    function _remapCorrect(q, keyMap) {
      if (!q.correct_option) return;
      const parts = String(q.correct_option)
        .split(",")
        .map((s) => s.trim().toUpperCase())
        .filter(Boolean);
      const next = [];
      for (const p of parts) {
        if (keyMap[p]) next.push(keyMap[p]);
      }
      const unique = Array.from(new Set(next)).sort((a, b) => OPTION_LETTERS.indexOf(a) - OPTION_LETTERS.indexOf(b));
      q.correct_option = unique.length ? unique.join(",") : null;
    }

    function setOptionCount(q, count) {
      const targetCount = Math.min(10, Math.max(2, Number(count) || 4));
      const oldKeys = optionKeys(q);
      const nextOpts = {};
      const keyMap = {};
      for (let i = 0; i < targetCount; i++) {
        const letter = OPTION_LETTERS[i];
        const prevLetter = oldKeys[i];
        nextOpts[letter] = prevLetter && q.options[prevLetter] != null ? q.options[prevLetter] : (q.options[letter] || "");
        keyMap[letter] = letter;
      }
      q.options = nextOpts;
      _remapCorrect(q, keyMap);
    }

    function addOption(q) {
      const keys = optionKeys(q);
      if (keys.length >= 10) return;
      setOptionCount(q, keys.length + 1);
    }

    function removeOption(q, idx) {
      const keys = optionKeys(q);
      if (keys.length <= 2 || idx < 0 || idx >= keys.length) return;
      const vals = keys.map((k) => q.options[k] || "");
      const keptKeys = keys.filter((_, i) => i !== idx);
      vals.splice(idx, 1);
      const nextOpts = {};
      const keyMap = {};
      for (let i = 0; i < keptKeys.length; i++) {
        const newKey = OPTION_LETTERS[i];
        nextOpts[newKey] = vals[i];
        keyMap[keptKeys[i]] = newKey;
      }
      q.options = nextOpts;
      _remapCorrect(q, keyMap);
    }

    function moveOption(q, idx, delta) {
      const keys = optionKeys(q);
      const targetIdx = idx + delta;
      if (targetIdx < 0 || targetIdx >= keys.length) return;
      const items = keys.map((k) => ({ origKey: k, val: q.options[k] || "" }));
      const tmp = items[idx];
      items[idx] = items[targetIdx];
      items[targetIdx] = tmp;
      const nextOpts = {};
      const keyMap = {};
      for (let i = 0; i < items.length; i++) {
        const newKey = OPTION_LETTERS[i];
        nextOpts[newKey] = items[i].val;
        keyMap[items[i].origKey] = newKey;
      }
      q.options = nextOpts;
      _remapCorrect(q, keyMap);
    }

    function convertToTrueFalse(q) {
      q.question_type = "true_false";
      q.options = { A: "True", B: "False" };
      if (q.correct_option !== "A" && q.correct_option !== "B") {
        q.correct_option = null;
      }
    }

    function isReviewAnswerSelected(q, opt) {
      if (!q.correct_option) return false;
      if (q.question_type === "multiple_correct") {
        return String(q.correct_option).split(",").map((s) => s.trim()).includes(opt);
      }
      return q.correct_option === opt;
    }

    function toggleReviewAnswer(q, opt) {
      if (q.question_type === "multiple_correct") {
        const cur = q.correct_option
          ? String(q.correct_option).split(",").map((s) => s.trim()).filter(Boolean)
          : [];
        const idx = cur.indexOf(opt);
        if (idx >= 0) cur.splice(idx, 1);
        else cur.push(opt);
        cur.sort((a, b) => OPTION_LETTERS.indexOf(a) - OPTION_LETTERS.indexOf(b));
        q.correct_option = cur.length ? cur.join(",") : null;
      } else {
        q.correct_option = q.correct_option === opt ? null : opt;
      }
    }

    function clampReviewTiming() {
      if (!reviewDraft.value) return;
      const fallbackDur = examTypes.find((t) => t.key === reviewDraft.value.type)?.duration || 60;
      const rawDur = Number(reviewDraft.value.duration_min);
      const dur = Number.isFinite(rawDur) && rawDur >= 1 ? Math.min(600, Math.round(rawDur)) : fallbackDur;
      reviewDraft.value.duration_min = dur;
      const rawUnlock = Number(reviewDraft.value.submit_unlock_minutes);
      const unlock = Number.isFinite(rawUnlock) && rawUnlock >= 0 ? Math.round(rawUnlock) : 0;
      reviewDraft.value.submit_unlock_minutes = Math.min(dur, unlock);
    }

    async function publishExam() {
      if (!reviewDraft.value || reviewDraft.value.questions.length === 0) return;
      clampReviewTiming();
      publishing.value = true;
      try {
        const draft = reviewDraft.value;
        const marksByType = {};
        for (const qt of ["tita", "fill_blank"]) {
          const cfg = draft.type_marks?.[qt] || {};
          const entry = {};
          if (cfg.correct !== "" && cfg.correct != null) entry.correct = Number(cfg.correct);
          if (cfg.negative !== "" && cfg.negative != null) entry.negative = Number(cfg.negative);
          if (Object.keys(entry).length > 0) marksByType[qt] = entry;
        }
        const usedNums = new Set();
        let nextFreeNum = draft.questions.reduce((m, item) => Math.max(m, Number(item.number) || 0), 0) + 1;
        const payload = {
          ...draft,
          marks_by_type: marksByType,
          questions: draft.questions.map((q) => {
            const qt = q.question_type === "numerical" ? "tita" : (q.question_type || "single_correct");
            const typed = TYPED_QTYPES.has(qt);
            const written = WRITTEN_QTYPES.has(qt);
            const cleanWarnings = Array.isArray(q.parse_warnings)
              ? q.parse_warnings.map((w) => String(w || "").trim()).filter(Boolean)
              : [];
            let qNum = Number(q.number) || 1;
            if (usedNums.has(qNum) && q.low_confidence) {
              const orig = qNum;
              while (usedNums.has(nextFreeNum)) nextFreeNum += 1;
              qNum = nextFreeNum;
              nextFreeNum += 1;
              cleanWarnings.push(`Kept duplicate source Q${orig} as Q${qNum}`);
            }
            usedNums.add(qNum);
            const parsedTags = String(q._tagsText || "")
              .split(",")
              .map((s) => s.trim())
              .filter(Boolean);
            const cleaned = {
              ...q,
              number: qNum,
              source_number: q.source_number ?? q.number ?? qNum,
              question_type: qt,
              options: (typed || written) ? {} : (q.options || {}),
              answer_kind: typed ? (q.answer_kind || "text") : "text",
              answer_source: q.answer_source || "manual",
              blank_count: typed ? Math.max(1, Number(q.blank_count || 1)) : 1,
              abs_tol: typed ? Number(q.abs_tol || 0) : 0,
              rel_tol: typed ? Number(q.rel_tol || 0) : 0,
              accepted_answers: typed && Array.isArray(q.accepted_answers) && !q.correct_option ? q.accepted_answers : [],
              marks_correct: q.marks_correct !== "" && q.marks_correct != null ? Number(q.marks_correct) : null,
              marks_negative: q.marks_negative !== "" && q.marks_negative != null ? Number(q.marks_negative) : null,
              content_format: q.content_format === "md" ? "md" : "plain",
              topic_path: String(q.topic_path || "").trim() || null,
              tags: parsedTags.length ? parsedTags : (Array.isArray(q.tags) ? q.tags : []),
              word_min: q.word_min !== "" && q.word_min != null ? Number(q.word_min) : null,
              word_max: q.word_max !== "" && q.word_max != null ? Number(q.word_max) : null,
              low_confidence: Boolean(q.low_confidence),
              parse_warnings: cleanWarnings.slice(0, 30),
            };
            delete cleaned._uid;
            delete cleaned._altDraft;
            delete cleaned._triage_status;
            delete cleaned._tagsText;
            delete cleaned._preview;
            return cleaned;
          }),
        };
        delete payload.type_marks;
        delete payload._assets;
        const pubRes = await api.post("/api/exams/publish", payload);
        const pubExam = pubRes.exam || {};
        // Download, SHA-256 verify, and store parsed images into IndexedDB device storage, then ACK to delete server copies
        if (
          draft.job_id &&
          Array.isArray(draft._assets) &&
          draft._assets.length > 0 &&
          typeof localDb !== "undefined" &&
          localDb.isAvailable() &&
          store.user?.id
        ) {
          const ackedKeys = [];
          const qByImg = {};
          for (const pq of pubExam.questions || []) {
            if (pq.image_asset_key) qByImg[pq.image_asset_key] = pq.id;
            if (pq.page_asset_key) qByImg[pq.page_asset_key] = pq.id;
          }
          for (const asset of draft._assets) {
            try {
              await localDb.downloadVerifyAndStore({
                userId: store.user.id,
                assetKey: asset.asset_key,
                url: asset.url,
                sha256: asset.sha256,
                mimeType: asset.mime_type,
                examId: pubExam.id,
                examTitle: pubExam.title,
                questionId: qByImg[asset.asset_key] || null,
                kind: asset.kind || "diagram",
                relPath: asset.rel_path,
              });
              ackedKeys.push(asset.asset_key);
            } catch (assetErr) {
              // Per-asset fallback: keep asset on server if QuotaExceededError or transfer failure occurs
              if (assetErr && (assetErr.name === "QuotaExceededError" || String(assetErr.message || "").includes("QuotaExceeded"))) {
                break;
              }
            }
          }
          if (ackedKeys.length > 0) {
            try {
              await api.post(`/api/import/${draft.job_id}/assets/ack`, { asset_keys: ackedKeys });
            } catch (_) {}
          }
          try {
            const est = await localDb.getStorageEstimate();
            if (est.pct >= 80) {
              store.toast(`Device storage is ${est.pct}% full. Delete old images or export a backup in Settings.`, "warning");
            }
          } catch (_) {}
        }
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
        if (store.user?.id && typeof localDb !== "undefined" && localDb.clearSwrCache) {
          await localDb.clearSwrCache(store.user.id);
        }
        store.toast("Test moved to trash (removed from tests, solutions & errors).", "info", async () => {
          await api.post(`/api/exams/${examId}/restore`, {});
          if (store.user?.id && typeof localDb !== "undefined" && localDb.clearSwrCache) {
            await localDb.clearSwrCache(store.user.id);
          }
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

    function reviewGroupFor(q) {
      if (!q) return null;
      const groups = reviewDraft.value?.groups || [];
      if (q.group_id) {
        const hit = groups.find(
          (g) => g && (g.group_id === q.group_id || g.group_key === q.group_id || String(g.id) === String(q.group_id))
        );
        if (hit && (hit.content || "").trim()) return hit;
      }
      const p = (q.passage || "").trim();
      if (!p) return null;
      return {
        id: q.group_id || `p-${q.id || q.question_number}`,
        group_id: q.group_id || `p-${q.id || q.question_number}`,
        title: "",
        content: p,
        content_format: q.content_format || "md",
        figures: [],
      };
    }

    onMounted(async () => {
      loadExams();
      try {
        const cfg = await api.get("/api/config");
        ocrAvailable.value = Boolean(cfg.ocr_available);
        markdownImportEnabled.value = Boolean(cfg.markdown_import_enabled);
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
      markdownImportEnabled,
      activeTypeLabel,
      exams,
      examSearch,
      examSort,
      sortedExams,
      formatExamDate,
      trashCount,
      loadingExams,
      isDragging,
      uploading,
      uploadPct,
      uploadStatusText,
      publishing,
      reviewDraft,
      reviewStage,
      hadInitialLowConf,
      unassignedBlocks,
      alignmentApplied,
      alignmentDraft,
      newRangeShift,
      alignmentPreview,
      filteredAlignmentRows,
      advanceAfterTriage,
      attachUnassignedBlock,
      makeQuestionFromUnassigned,
      ignoreUnassignedBlock,
      addRangeShift,
      setAlignmentOverride,
      applyAlignmentAndContinue,
      skipAlignment,
      showMarkdown,
      markdownText,
      mdTextareaRef,
      formatPanelOpen,
      onMarkdownFileSelected,
      insertMdSnippet,
      loadMdSample,
      tidyMarkdownInput,
      jumpToMdLine,
      isWrittenQ,
      clearingCache,
      activePageIdx,
      reparseMode,
      reparsingPage,
      reparseCurrentPage,
      reparseFresh,
      lowConfCount,
      triageQuestions,
      pendingTriageCount,
      fixedTriageCount,
      keptAsIsCount,
      duplicateNumberSet,
      displayedReviewItems,
      markQuestionFixed,
      keepQuestionAsIs,
      keepAllLowConfAsIs,
      backToTriage,
      autoRenumberDuplicates,
      cropTargetIdx,
      cropImgRef,
      cropBox,
      reviewShotIdx,
      mdShotModalOpen,
      mdShotTargetIdx,
      mdShotFileInput,
      mdShotImgUrl,
      mdShotAlt,
      mdShotCaption,
      mdShotUploading,
      mdCropImgRef,
      mdCropBox,
      openScreenshotModal,
      closeScreenshotModal,
      openQuestionCrop,
      resetMdCrop,
      onMdEditorPaste,
      onMdFileDrop,
      onReviewShotPaste,
      onReviewShotDrop,
      onShotModalPaste,
      onShotModalDrop,
      onShotFilePicked,
      startMdCrop,
      moveMdCrop,
      endMdCrop,
      confirmInsertScreenshot,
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
      isTypedQ,
      typedAlternatives,
      addTypedAlternative,
      removeTypedAlternative,
      onQuestionTypeChange,
      optionKeys,
      setOptionCount,
      addOption,
      removeOption,
      moveOption,
      convertToTrueFalse,
      isReviewAnswerSelected,
      toggleReviewAnswer,
      reviewGroupFor,
      clampReviewTiming,
      publishExam,
      startExam,
      deleteExam,
      emptyTrash,
    };
  },
};
if (typeof window !== "undefined") window.TakeTestView = TakeTestView;
