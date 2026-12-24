/* Section 3: Answers & Solutions */

const SolutionsView = {
  template: `
    <div>
      <ef-page-header
        title="Answers & Solutions"
        description="Upload an answer key or solutions PDF, review your responses, and add study notes."
        help-tip="Upload an answer key PDF or fill the Manual Key Grid, inspect wrong/skipped items, or save self-review points for written answers."
      >
        <template #actions>
          <div class="d-flex flex-wrap align-items-center gap-2">
            <label for="solutionsTestSearch" class="visually-hidden">Search submitted tests</label>
            <input
              id="solutionsTestSearch"
              type="search"
              aria-label="Search submitted tests"
              class="form-control ef-touch-target"
              style="width: 185px;"
              placeholder="Search tests..."
              v-model="testSearch"
            />
            <select id="solutionsSortSelect" aria-label="Sort submitted tests by date" class="form-select ef-touch-target" style="width: auto;" v-model="attemptSort">
              <option value="newest">Newest first</option>
              <option value="oldest">Oldest first</option>
            </select>
            <select aria-label="Select submitted test attempt" class="form-select ef-touch-target" style="max-width: 340px;" v-model="selectedAttemptId" @change="loadAttempt">
              <option v-if="sortedAttempts.length === 0" disabled value="">No matching tests</option>
              <option v-for="att in sortedAttempts" :key="att.id" :value="att.id">
                {{ att.is_retry ? '[Retry] ' : '' }}{{ att.exam_title }} · {{ att.has_answer_key ? (att.score + '/' + att.max_score) : 'Unscored' }} ({{ att.exam_type }}){{ att.started_at ? ' · ' + formatAttemptDate(att.submitted_at || att.started_at) : '' }}
              </option>
            </select>
          </div>
        </template>
      </ef-page-header>

      <div v-if="attempts.length === 0" class="ef-card">
        <ef-empty-state
          kind="exams"
          title="No submitted attempts yet"
          description="Complete a mock test first, then return here to upload answer keys and review solutions."
          primary-label="Take a Test"
          @primary="$router.push('/take-test')"
        />
      </div>

      <template v-else>
        <!-- Date-Wise Submitted Exam Cards -->
        <section id="solutionsTestCardsGrid" class="ef-err-tests-section mb-4" aria-label="Submitted tests date-wise">
          <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
            <div>
              <h2 class="h5 mb-0">Submitted Tests (Sorted Date-Wise)</h2>
              <p class="small text-muted mb-0">Click any test card to inspect its answers, score breakdown &amp; solutions, or delete a test.</p>
            </div>
            <div class="d-flex align-items-center gap-2">
              <span class="ef-chip ef-tone-neutral">{{ sortedAttempts.length }} test{{ sortedAttempts.length === 1 ? '' : 's' }}</span>
            </div>
          </div>

          <div v-if="sortedAttempts.length === 0" class="border rounded p-3 text-center small text-muted">
            No submitted tests match your search.
          </div>

          <div v-else class="ef-err-test-grid">
            <article
              v-for="att in sortedAttempts"
              :key="'sol-card-' + att.id"
              class="ef-err-test-card"
              :class="{ 'is-active': att.id === selectedAttemptId }"
            >
              <div class="ef-err-test-card-head">
                <div class="d-flex flex-wrap align-items-center gap-1">
                  <span class="ef-err-date-pill">
                    <i class="bi bi-calendar3" aria-hidden="true"></i>
                    {{ formatAttemptDate(att.submitted_at || att.started_at) || 'Recent' }}
                  </span>
                  <span class="ef-chip ef-tone-neutral">{{ att.duration_min ? att.duration_min + 'm' : att.exam_type }}</span>
                  <span v-if="att.is_retry" class="ef-chip ef-tone-info">Retry</span>
                </div>
                <button
                  v-if="att.exam_id"
                  type="button"
                  class="ef-err-card-del-btn"
                  :aria-label="'Delete test ' + att.exam_title"
                  :title="'Delete ' + att.exam_title + ' everywhere'"
                  @click.stop="removeExamById(att.exam_id, att.exam_title)"
                >
                  <i class="bi bi-trash3" aria-hidden="true"></i>
                  <span class="d-none d-sm-inline">Delete</span>
                </button>
              </div>
              <button
                type="button"
                class="ef-err-test-card-btn"
                :aria-pressed="att.id === selectedAttemptId ? 'true' : 'false'"
                @click="selectAttemptCard(att.id)"
              >
                <div class="ef-err-test-card-title">{{ att.exam_title }}</div>
                <div class="d-flex flex-wrap gap-1 mt-1">
                  <span class="ef-chip" :class="att.has_answer_key ? 'ef-tone-accent' : 'ef-tone-warning'">
                    {{ att.has_answer_key ? (att.score + '/' + att.max_score) : 'Unscored' }}
                  </span>
                  <span class="ef-chip ef-tone-success">{{ att.correct_count || 0 }} Correct</span>
                  <span class="ef-chip ef-tone-danger">{{ att.wrong_count || 0 }} Wrong</span>
                  <span class="ef-chip ef-tone-neutral">{{ att.skipped_count || 0 }} Skipped</span>
                </div>
                <div v-if="(att.total_questions || 0) > 0" class="ef-err-progress-track" aria-hidden="true">
                  <div class="ef-err-progress-mastered" :style="{ width: (((att.correct_count || 0) / att.total_questions) * 100) + '%' }"></div>
                  <div class="ef-sol-progress-wrong" :style="{ width: (((att.wrong_count || 0) / att.total_questions) * 100) + '%' }"></div>
                </div>
                <div class="ef-err-card-cta">
                  <span>{{ att.total_questions || 0 }} question{{ (att.total_questions || 0) === 1 ? '' : 's' }}</span>
                  <span>{{ att.id === selectedAttemptId ? 'Viewing solutions \u2713' : 'View solutions \u2192' }}</span>
                </div>
              </button>
            </article>
          </div>
        </section>

        <template v-if="detail">
        <!-- Answer Key & Solutions Action Bar -->
        <div ref="solDetailRef" id="solutionsDetailBar" class="ef-card mb-4">
          <div class="d-flex flex-wrap justify-content-between align-items-center gap-3">
            <div>
              <h2 class="h5 mb-1">
                {{ detail.exam.title }}
                <span v-if="detail.attempt.is_retry" class="badge bg-info text-dark ms-2">Retry</span>
                <span v-if="hasUnverifiedPdfKey" class="badge ef-badge-info ms-2">Keys: from PDF, unverified</span>
              </h2>
              <div class="small text-muted" v-if="detail.attempt.has_answer_key">
                Score: <strong class="text-body">{{ detail.attempt.score }} / {{ detail.attempt.max_score }}</strong> ·
                <span class="text-success-emphasis">{{ detail.attempt.correct_count }} Correct</span> ·
                <span class="text-danger-emphasis">{{ detail.attempt.wrong_count }} Wrong</span> ·
                <span>{{ detail.attempt.skipped_count }} Skipped</span>
                <span v-if="detail.attempt.no_key_count > 0" class="ms-1 text-warning-emphasis fw-semibold">
                  · {{ detail.attempt.no_key_count }} Unscored (no key)
                </span>
              </div>
              <div class="d-flex flex-wrap gap-2 mt-2" v-if="detail.section_totals && detail.section_totals.length > 0 && detail.attempt.has_answer_key">
                <span v-for="st in detail.section_totals" :key="st.subject" class="badge bg-body-secondary text-body border">
                  {{ st.subject }}: {{ st.earned }} / {{ st.max_score }}
                </span>
              </div>
              <div class="small text-warning fw-semibold" v-else>
                <i class="bi bi-info-circle me-1"></i>Not scored yet, upload answer key ({{ detail.attempt.attempted_count }}/{{ detail.attempt.total_questions }} attempted)
              </div>
              <div v-if="pendingSelfReviewCount > 0" class="alert alert-warning py-2 px-3 small mt-2 mb-0 d-flex align-items-center gap-2">
                <i class="bi bi-pencil-square" aria-hidden="true"></i>
                <span><strong>{{ pendingSelfReviewCount }}</strong> written answer{{ pendingSelfReviewCount === 1 ? '' : 's' }} need self-review.</span>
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

        <!-- Filters & Question / Answer Key Search -->
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
          <ef-segmented
            :options="['All', 'Wrong', 'Skipped', 'Correct', 'Marked', 'Needs Review'].map((f) => ({ id: f, label: f }))"
            v-model="filter"
            aria-label="Filter solutions by result"
          />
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

        <!-- Question Cards -->
        <div ref="listRef" class="d-flex flex-column gap-3">
          <div v-for="q in filteredQuestions" :key="q.id" class="ef-card">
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
              <button class="btn btn-sm btn-link p-0 text-decoration-none" @click="toggleStar(q)" title="Star question">
                <i class="bi fs-5" :class="q.starred ? 'bi-star-fill text-warning' : 'bi-star text-muted'"></i>
              </button>
            </div>

            <div v-if="questionGroup(q)" class="p-2 mb-3 rounded border bg-body-tertiary small">
              <strong class="d-block text-muted mb-1">{{ questionGroup(q).title || 'Shared Context' }}</strong>
              <ef-rich
                :content="questionGroup(q).content"
                :content-format="questionGroup(q).content_format || 'md'"
                :question-id="'sol-grp-' + questionGroup(q).id"
                scope="group"
                :figures="questionGroup(q).figures || []"
                :exam-id="q.exam_id"
                :exam-title="detail.exam.title"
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
                :exam-title="detail.exam.title"
              />
            </div>
            <div v-if="q.image_path" class="mb-3">
              <ef-asset
                :asset-key="q.image_asset_key || ''"
                :src="'/uploads/' + q.image_path"
                :sha256="q.image_sha256 || ''"
                :storage="q.image_storage || 'server'"
                :exam-id="q.exam_id"
                :exam-title="detail.exam.title"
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
                      :exam-title="detail.exam.title"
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
                    :exam-title="detail.exam.title"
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
                  <span class="ef-mono fw-semibold">Awarded: {{ rubricTotal(q) }} / {{ rubricMax(q) }}</span>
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
                        :value="getSelfScore(q, rIdx)"
                        @input="setSelfScore(q, rIdx, $event.target.value, item.marks)"
                      />
                    </div>
                  </div>
                </div>
                <div v-if="!q.rubric || !q.rubric.length" class="mb-2">
                  <label class="form-label small mb-1" :for="'selfSingle-' + q.id">Manual Marks (out of {{ q.marks_correct ?? detail.exam.marks_correct }})</label>
                  <input
                    :id="'selfSingle-' + q.id"
                    type="number"
                    step="0.5"
                    min="0"
                    :max="q.marks_correct ?? detail.exam.marks_correct"
                    class="form-control form-control-sm"
                    style="max-width: 140px;"
                    :value="getSelfScore(q, 0)"
                    @input="setSelfScore(q, 0, $event.target.value, q.marks_correct ?? detail.exam.marks_correct)"
                  />
                </div>
                <button type="button" class="btn btn-ef-primary btn-sm" @click="saveSelfReview(q)">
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

            <div class="d-flex flex-wrap gap-2 mb-3" v-if="q.response?.id && detail.attempt.status === 'submitted'">
              <button
                v-if="q.response.is_correct !== true"
                type="button"
                class="btn btn-outline-success btn-sm"
                @click="overrideResponseGrade(q, true)"
              >Mark my answer correct</button>
              <button
                v-else
                type="button"
                class="btn btn-outline-danger btn-sm"
                @click="overrideResponseGrade(q, false)"
              >Mark my answer incorrect</button>
              <button
                v-if="q.response.override_correct !== null && q.response.override_correct !== undefined"
                type="button"
                class="btn btn-outline-secondary btn-sm"
                @click="overrideResponseGrade(q, null)"
              >Clear Override</button>
              <button
                v-if="canAcceptAlternative(q)"
                type="button"
                class="btn btn-outline-primary btn-sm"
                @click="acceptAsAlternative(q)"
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
                :exam-title="detail.exam.title"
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
                :exam-title="detail.exam.title"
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
                @change="saveNote(q)"
              />
            </div>
          </div>
        </div>
        </template>
      </template>

      <!-- Manual Answer Key Grid Modal -->
      <div class="ef-modal-backdrop" v-if="manualKeyOpen" @click.self="manualKeyOpen = false" role="dialog" aria-modal="true" aria-label="Manual Answer Key Grid">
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
      <div class="ef-modal-backdrop" v-if="alignModalOpen" @click.self="alignModalOpen = false" role="dialog" aria-modal="true" aria-label="Align Answer Key">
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
    const { ref, reactive, computed, onMounted, nextTick } = Vue;
    const route = VueRouter.useRoute();

    const attempts = ref([]);
    const selectedAttemptId = ref(null);
    const detail = ref(null);
    const filter = ref("All");
    const testSearch = ref("");
    const attemptSort = ref("newest");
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
      if (q.group_id && groupsById.value[q.group_id]) {
        return groupsById.value[q.group_id];
      }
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

    const filteredAlignRows = computed(() => {
      const rows = alignPreview.value?.rows || [];
      if (alignProblemsOnly.value) return rows.filter((r) => r.status !== "ok");
      return rows;
    });

    const sortedAttempts = computed(() => {
      const q = testSearch.value.trim().toLowerCase();
      const base = q
        ? attempts.value.filter((a) => `${a.exam_title || ""} ${a.exam_type || ""} ${formatAttemptDate(a.submitted_at || a.started_at)}`.toLowerCase().includes(q))
        : attempts.value;
      const dir = attemptSort.value === "oldest" ? 1 : -1;
      return [...base].sort((a, b) => {
        const ta = Date.parse(a.submitted_at || a.started_at || "") || 0;
        const tb = Date.parse(b.submitted_at || b.started_at || "") || 0;
        if (ta !== tb) return (ta - tb) * dir;
        return ((Number(a.id) || 0) - (Number(b.id) || 0)) * dir;
      });
    });

    function formatAttemptDate(isoStr) {
      if (!isoStr) return "";
      const dt = new Date(isoStr);
      if (Number.isNaN(dt.getTime())) return "";
      try {
        return new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric", year: "numeric" }).format(dt);
      } catch (_) {
        return isoStr.slice(0, 10);
      }
    }

    const filteredQuestions = computed(() => {
      if (!detail.value) return [];
      const qSearch = questionSearch.value.trim().toLowerCase();
      return detail.value.questions.filter((q) => {
        const r = q.response || {};
        if (filter.value === "Needs Review" && !(WRITTEN_QTYPES.has(q.question_type) && r.review_status === "pending")) return false;
        else if (filter.value === "Wrong" && !(r.chosen_option && r.is_correct === false)) return false;
        else if (filter.value === "Skipped" && !(!r.chosen_option && !r.answer_text)) return false;
        else if (filter.value === "Correct" && r.is_correct !== true) return false;
        else if (filter.value === "Marked" && !r.marked) return false;
        if (qSearch) {
          const optsStr = q.options ? Object.values(q.options).join(" ") : "";
          const accStr = Array.isArray(q.accepted_answers) ? JSON.stringify(q.accepted_answers) : "";
          const hay = `${q.number} ${q.subject || ""} ${q.topic || ""} ${q.text || ""} ${optsStr} ${q.correct_option || ""} ${accStr} ${q.explanation || ""} ${q.model_answer || ""} ${q.note || ""}`.toLowerCase();
          if (!hay.includes(qSearch)) return false;
        }
        return true;
      });
    });

    async function loadAttempts() {
      const uid = store.user?.id;
      const cacheKey = "solutions:attempts";
      if (uid && typeof localDb !== "undefined" && localDb.getSwrCache) {
        const cached = await localDb.getSwrCache(uid, cacheKey);
        if (cached && Array.isArray(cached.attempts)) {
          attempts.value = cached.attempts.filter((a) => a.status === "submitted");
        }
      }
      const res = await api.get("/api/attempts");
      attempts.value = (res.attempts || []).filter((a) => a.status === "submitted");
      if (uid && typeof localDb !== "undefined" && localDb.setSwrCache) {
        localDb.setSwrCache(uid, cacheKey, res).catch(() => {});
      }
      const qAttempt = parseInt(route.query.attempt, 10);
      if (qAttempt && attempts.value.some((a) => a.id === qAttempt)) {
        selectedAttemptId.value = qAttempt;
      } else if (sortedAttempts.value.length > 0) {
        selectedAttemptId.value = sortedAttempts.value[0].id;
      } else {
        selectedAttemptId.value = null;
        detail.value = null;
      }
      if (selectedAttemptId.value) await loadAttempt();
    }

    async function removeExamById(exId, exTitle = "test") {
      if (!exId) return;
      try {
        await api.del(`/api/exams/${exId}`);
        if (store.user?.id && typeof localDb !== "undefined" && localDb.clearSwrCache) {
          await localDb.clearSwrCache(store.user.id);
        }
        if (detail.value?.exam?.id === exId) {
          detail.value = null;
        }
        store.toast(`Removed "${exTitle}" everywhere.`, "info", async () => {
          await api.post(`/api/exams/${exId}/restore`, {});
          if (store.user?.id && typeof localDb !== "undefined" && localDb.clearSwrCache) {
            await localDb.clearSwrCache(store.user.id);
          }
          await loadAttempts();
        });
        await loadAttempts();
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function removeCurrentExam() {
      const exId = detail.value?.exam?.id;
      const exTitle = detail.value?.exam?.title || "test";
      await removeExamById(exId, exTitle);
    }

    async function selectAttemptCard(attId) {
      if (!attId) return;
      selectedAttemptId.value = attId;
      await loadAttempt();
      await nextTick();
      if (solDetailRef.value && typeof solDetailRef.value.scrollIntoView === "function") {
        const reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        solDetailRef.value.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "start" });
      }
    }

    async function loadAttempt() {
      if (!selectedAttemptId.value) return;
      detail.value = await api.get(`/api/attempts/${selectedAttemptId.value}`);
      await nextTick();
      renderMathIn(listRef.value);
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

    const OPTION_LETTERS = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"];
    const TYPED_QTYPES = new Set(["numerical", "tita", "fill_blank"]);
    const WRITTEN_QTYPES = new Set(["short_answer", "long_answer"]);
    const selfDrafts = reactive({});

    function isTypedQ(q) {
      return Boolean(q && TYPED_QTYPES.has(q.question_type));
    }

    function isWrittenQ(q) {
      return Boolean(q && WRITTEN_QTYPES.has(q.question_type));
    }

    function _ensureSelfDraft(q) {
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

    function getSelfScore(q, idx) {
      return _ensureSelfDraft(q)[idx] ?? 0;
    }

    function setSelfScore(q, idx, val, maxVal) {
      const arr = _ensureSelfDraft(q);
      let num = parseFloat(val);
      if (Number.isNaN(num) || num < 0) num = 0;
      if (maxVal != null && num > Number(maxVal)) num = Number(maxVal);
      arr[idx] = num;
    }

    function rubricTotal(q) {
      return _ensureSelfDraft(q).reduce((s, x) => s + Number(x || 0), 0);
    }

    function rubricMax(q) {
      const rb = q.rubric || [];
      if (rb.length) return rb.reduce((s, item) => s + Number(item.marks || 0), 0);
      return Number(q.marks_correct ?? detail.value?.exam?.marks_correct ?? 0);
    }

    async function saveSelfReview(q) {
      if (!q?.response?.id || !detail.value?.attempt?.id) return;
      try {
        const rawArr = _ensureSelfDraft(q);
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
        await loadAttempt();
      } catch (err) {
        store.toast(err.message || "Could not save self-review.", "error");
      }
    }

    function formatBlankAnswer(raw) {
      if (!raw) return "";
      const parts = String(raw).split(/\s*;;\s*/);
      if (parts.length <= 1) return String(raw);
      return parts.map((p, idx) => `Blank ${idx + 1}: ${p || '—'}`).join(" | ");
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

    async function overrideResponseGrade(q, nextVal) {
      if (!q?.response?.id || !detail.value?.attempt?.id) return;
      try {
        await api.post(`/api/attempts/${detail.value.attempt.id}/responses/${q.response.id}/override`, {
          override_correct: nextVal,
        });
        store.toast(nextVal === null ? "Override cleared." : "Grade override applied.", "success");
        await loadAttempts();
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
        await loadAttempts();
      } catch (err) {
        store.toast(err.message, "error");
      }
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

    function optionHighlight(q, opt) {
      const chosen = String(q.response?.chosen_option || "");
      const correct = String(q.correct_option || "");
      const chosenSet = q.question_type === "multiple_correct" ? chosen.split(",").map((s) => s.trim()) : [chosen];
      const correctSet = q.question_type === "multiple_correct" ? correct.split(",").map((s) => s.trim()) : [correct];
      if (correct && correctSet.includes(opt)) return "border-success bg-success-subtle";
      if (chosen && chosenSet.includes(opt) && correct && !correctSet.includes(opt)) return "border-danger bg-danger-subtle";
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
        await loadAttempts();
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    onMounted(loadAttempts);

    return {
      attempts,
      sortedAttempts,
      formatAttemptDate,
      testSearch,
      attemptSort,
      questionSearch,
      removeCurrentExam,
      removeExamById,
      selectAttemptCard,
      selectedAttemptId,
      solDetailRef,
      detail,
      filter,
      filteredQuestions,
      manualKeyOpen,
      manualGrid,
      alignModalOpen,
      alignPreview,
      alignProblemsOnly,
      alignForm,
      filteredAlignRows,
      hasUnverifiedPdfKey,
      hasQuestionKey,
      openAlignModal,
      refreshAlignPreview,
      editAlignRow,
      uploadAlignKeyPdf,
      applyAlignModal,
      listRef,
      loadAttempt,
      statusLabel,
      statusChipClass,
      isTypedQ,
      isWrittenQ,
      questionGroup,
      pendingSelfReviewCount,
      getSelfScore,
      setSelfScore,
      rubricTotal,
      rubricMax,
      saveSelfReview,
      formatBlankAnswer,
      formatAcceptedKey,
      canAcceptAlternative,
      overrideResponseGrade,
      acceptAsAlternative,
      questionOptionKeys,
      isGridSelected,
      toggleGridOption,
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
if (typeof window !== "undefined") window.SolutionsView = SolutionsView;

