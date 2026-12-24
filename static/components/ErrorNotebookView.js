/* Error Analysis — Calm Grouped Mistake Review & Quick Review Mode (Prompt 21 Part 3) */

const ErrorNotebookView = {
  template: `
    <div id="errorsRoot" class="pb-5">
      <ef-page-header
        title="Error Analysis"
        :description="headerSubtitle"
        help-tip="Wrongly answered questions land here automatically (skipped questions are excluded). Review each question and explanation directly, or open Review tools to tag reasons and practice in Retry Mode."
        :overflow-items="overflowMenuItems"
        class="no-print"
      >
        <template #actions>
          <div class="d-flex flex-wrap align-items-center gap-2">
            <label for="errTestSearchInput" class="visually-hidden">Search tests</label>
            <input
              v-if="availableExams.length > 0"
              id="errTestSearchInput"
              type="search"
              aria-label="Search tests"
              class="form-control ef-touch-target"
              style="width: 170px;"
              placeholder="Filter tests..."
              v-model="testSearchText"
            />
            <select
              v-if="availableExams.length > 0"
              id="errExamSortSelect"
              aria-label="Sort tests by date"
              class="form-select ef-touch-target"
              style="width: auto;"
              v-model="errSortOrder"
            >
              <option value="newest">Newest first</option>
              <option value="oldest">Oldest first</option>
            </select>
            <select
              v-if="availableExams.length > 0"
              id="errExamSelect"
              aria-label="Select test"
              class="form-select ef-touch-target"
              style="max-width: 340px;"
              v-model="selectedExamKey"
              @change="visibleCount = 25"
            >
              <option v-for="ex in filteredAvailableExams" :key="ex.key" :value="ex.key">
                {{ ex.title }} · {{ ex.count }} wrong ({{ ex.examType }}){{ ex.latestDate ? ' · ' + formatErrDate(ex.latestDate) : '' }}
              </option>
              <option v-if="filteredAvailableExams.length > 1" value="__all__">
                All Tests ({{ errors.length }} wrong)
              </option>
            </select>
          </div>
          <button
            type="button"
            class="btn btn-outline-secondary btn-sm ef-touch-target"
            :disabled="!loading && scopedErrors.length === 0"
            @click="startFlashReview"
          >
            <i class="bi bi-card-checklist me-1" aria-hidden="true"></i>Review one by one
          </button>
          <button
            type="button"
            data-testid="retry-mode-btn"
            class="btn btn-ef-primary ef-touch-target"
            :disabled="!loading && unresolvedCount === 0"
            title="Practice mistakes (Retry Mode)"
            @click="startRetryQuiz"
          >
            <i class="bi bi-arrow-repeat me-1" aria-hidden="true"></i>Practice these mistakes ({{ unresolvedCount }})
          </button>
        </template>
      </ef-page-header>

      <!-- Dismissible First-Visit 3-Step Coach Marks -->
      <div
        v-if="coachStep > 0"
        class="ef-card mb-3 border-primary-subtle py-2 px-3 d-flex flex-wrap justify-content-between align-items-center gap-2 no-print"
        role="region"
        aria-label="Quick Error Analysis guide"
      >
        <div class="small">
          <span class="badge ef-badge-accent me-2">Tip {{ coachStep }} of 3</span>
          <span v-if="coachStep === 1">Click any status chip above or open <strong>Filters</strong> to focus on weak subjects.</span>
          <span v-else-if="coachStep === 2">Each mistake shows the full question and explanation directly; tap <strong>Review tools</strong> to tag reasons, update status, or add a note.</span>
          <span v-else>Use <strong>Review one by one</strong> or <strong>Practice these mistakes</strong> to clear your queue.</span>
        </div>
        <div class="d-flex gap-2">
          <button v-if="coachStep < 3" type="button" class="btn btn-outline-primary btn-sm ef-touch-target" @click="coachStep++">Next</button>
          <button type="button" class="btn btn-outline-secondary btn-sm ef-touch-target" @click="dismissCoach">Got it</button>
        </div>
      </div>

      <!-- 4 Summary / Quick Status Filter Chips -->
      <div class="row g-2 mb-3 no-print">
        <div class="col-6 col-md-3">
          <ef-stat-chip
            clickable
            label="To review"
            :value="statusCounts.all"
            icon="bi-collection"
            tone="accent"
            :active="filterStatus === ''"
            @click="setStatusChip('')"
          />
        </div>
        <div class="col-6 col-md-3">
          <ef-stat-chip
            clickable
            label="To practice"
            :value="statusCounts.unresolved"
            icon="bi-exclamation-circle"
            tone="danger"
            :active="filterStatus === 'Unresolved'"
            @click="setStatusChip('Unresolved')"
          />
        </div>
        <div class="col-6 col-md-3">
          <ef-stat-chip
            clickable
            label="Revising"
            :value="statusCounts.revised"
            icon="bi-arrow-repeat"
            tone="warning"
            :active="filterStatus === 'Revised'"
            @click="setStatusChip('Revised')"
          />
        </div>
        <div class="col-6 col-md-3">
          <ef-stat-chip
            clickable
            label="Mastered"
            :value="statusCounts.mastered"
            icon="bi-check2-circle"
            tone="success"
            :active="filterStatus === 'Mastered'"
            @click="setStatusChip('Mastered')"
          />
        </div>
      </div>

      <!-- Date-Wise Test Cards Grid (click any test card to view its mistakes, or delete directly) -->
      <section v-if="!loading && availableExams.length > 0" class="ef-err-tests-section mb-3 no-print" aria-label="Tests sorted by date">
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
          <div>
            <h2 class="h6 mb-0">Tests with Mistakes (Sorted Date-Wise)</h2>
            <small class="ef-text-secondary">Click any test card to inspect its wrong questions and explanations, or delete a test directly.</small>
          </div>
          <div class="d-flex flex-wrap align-items-center gap-2">
            <span class="ef-chip ef-tabular">{{ filteredAvailableExams.length }} test{{ filteredAvailableExams.length === 1 ? '' : 's' }}</span>
            <button
              v-if="filteredAvailableExams.length > 1"
              type="button"
              id="errShowAllTestsBtn"
              class="btn btn-sm ef-touch-target"
              :class="selectedExamKey === '__all__' ? 'btn-ef-primary' : 'btn-outline-secondary'"
              @click="selectExamCard('__all__')"
            >
              All Tests ({{ errors.length }})
            </button>
          </div>
        </div>

        <div v-if="filteredAvailableExams.length === 0" class="small ef-text-secondary py-2">
          No tests match "{{ testSearchText }}".
        </div>

        <div v-else id="errTestCardsGrid" class="ef-err-test-grid">
          <article
            v-for="ex in filteredAvailableExams"
            :key="ex.key"
            class="ef-err-test-card"
            :class="{ 'is-active': selectedExamKey === ex.key }"
            :data-testid="'err-test-card-' + ex.key"
          >
            <div class="ef-err-test-card-head">
              <div class="d-flex flex-wrap align-items-center gap-1">
                <span class="ef-err-date-pill">
                  <i class="bi bi-calendar3" aria-hidden="true"></i>
                  {{ formatErrDate(ex.latestDate) || 'Recent' }}
                </span>
                <span class="ef-chip ef-tone-accent">{{ ex.examType }}</span>
              </div>
              <button
                v-if="ex.examId"
                type="button"
                class="ef-err-card-del-btn"
                :aria-label="'Delete test ' + ex.title"
                title="Delete this test everywhere"
                @click="removeSelectedExam(ex.examId, ex.title)"
              >
                <i class="bi bi-trash3" aria-hidden="true"></i>
                <span class="d-none d-sm-inline">Delete</span>
              </button>
            </div>

            <button
              type="button"
              class="ef-err-test-card-btn"
              :aria-pressed="selectedExamKey === ex.key ? 'true' : 'false'"
              @click="selectExamCard(ex.key)"
            >
              <div class="ef-err-test-card-title ef-line-clamp-2">{{ ex.title }}</div>
              <div class="d-flex flex-wrap gap-2 small mb-1">
                <span class="ef-chip ef-tone-danger ef-tabular">{{ ex.unresolvedCount }} To practice</span>
                <span v-if="ex.revisedCount > 0" class="ef-chip ef-tone-warning ef-tabular">{{ ex.revisedCount }} Revising</span>
                <span v-if="ex.masteredCount > 0" class="ef-chip ef-tone-success ef-tabular">{{ ex.masteredCount }} Mastered</span>
              </div>
              <div class="ef-err-progress-track" aria-hidden="true">
                <div class="ef-err-progress-mastered" :style="{ width: (ex.count ? Math.round((ex.masteredCount / ex.count) * 100) : 0) + '%' }"></div>
                <div class="ef-err-progress-revised" :style="{ width: (ex.count ? Math.round((ex.revisedCount / ex.count) * 100) : 0) + '%' }"></div>
              </div>
              <div class="ef-err-card-cta">
                <span>{{ ex.count }} wrong {{ ex.count === 1 ? 'question' : 'questions' }}</span>
                <span>{{ selectedExamKey === ex.key ? 'Viewing mistakes ✓' : 'View mistakes →' }}</span>
              </div>
            </button>
          </article>
        </div>
      </section>

      <!-- Calm Top Filter Row (Exam length + Revise Today + Search + Filters Sheet) -->
      <div class="ef-err-toolbar-card mb-3 p-3 no-print">
        <div class="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-2">
          <ef-segmented
            :options="typeOptions"
            :model-value="activeType"
            aria-label="Filter by exam length"
            @update:modelValue="(v) => { activeType = v; loadErrors(); }"
          />
          <ef-filter-chip
            label="Revise today"
            :active="dueTodayOnly"
            @click="dueTodayOnly = !dueTodayOnly; loadErrors()"
          />
        </div>

        <div class="d-flex flex-wrap align-items-center gap-2">
          <div class="flex-grow-1" style="min-width: 220px;">
            <label for="errSearchInput" class="visually-hidden">Search question or note</label>
            <input
              id="errSearchInput"
              type="search"
              aria-label="Search question or note"
              class="form-control ef-touch-target"
              placeholder="Search mistakes, keys, explanations, or notes..."
              v-model="searchText"
              @input="loadErrors"
            />
          </div>
          <button
            type="button"
            id="errorsFiltersBtn"
            class="btn btn-outline-secondary ef-touch-target"
            @click="filterSheetOpen = true"
          >
            <i class="bi bi-funnel me-1" aria-hidden="true"></i>Filters<span v-if="activeSheetFilterCount"> ({{ activeSheetFilterCount }})</span>
          </button>
        </div>

        <!-- Active Removable Filter Chips -->
        <div v-if="activeSheetFilterCount > 0 || filterStatus" class="d-flex flex-wrap gap-2 mt-2 pt-2 border-top">
          <ef-filter-chip v-if="filterStatus" :label="'Status: ' + statusDisplay(filterStatus)" :active="true" :removable="true" @remove="filterStatus = ''; loadErrors()" />
          <ef-filter-chip v-if="filterSubject" :label="'Subject: ' + filterSubject" :active="true" :removable="true" @remove="filterSubject = ''; loadErrors()" />
          <ef-filter-chip v-if="filterTag" :label="'Reason: ' + filterTag" :active="true" :removable="true" @remove="filterTag = ''; loadErrors()" />
          <ef-filter-chip v-if="filterTopicPath" :label="'Topic: ' + filterTopicPath" :active="true" :removable="true" @remove="filterTopicPath = ''; loadErrors()" />
          <ef-filter-chip v-if="filterQTag" :label="'Tag: #' + filterQTag" :active="true" :removable="true" @remove="filterQTag = ''; loadErrors()" />
          <ef-filter-chip v-if="filterYear" :label="'Year: ' + filterYear" :active="true" :removable="true" @remove="filterYear = ''; loadErrors()" />
          <ef-filter-chip v-if="filterSource" :label="'Source: ' + filterSource" :active="true" :removable="true" @remove="filterSource = ''; loadErrors()" />
        </div>
      </div>

      <!-- Loading Skeleton -->
      <div v-if="loading" class="ef-card p-4">
        <ef-skeleton :lines="4" height="22px" />
      </div>

      <!-- Calm Empty State -->
      <ef-empty-state
        v-else-if="scopedErrors.length === 0"
        kind="errors"
        title="No mistakes found"
        description="Nice work — either this filter is clear or you have already mastered these questions."
        :primary-label="activeSheetFilterCount || filterStatus || searchText || dueTodayOnly ? 'Clear all filters' : ''"
        @primary="clearAllFilters"
      />

      <!-- Selected Test Summary Header + Wrong Questions & Explanations -->
      <div v-else id="errMistakesPanel" ref="errListRef" class="d-flex flex-column gap-3">
        <div v-if="activeExamMeta" class="ef-err-selected-banner">
          <div class="d-flex flex-wrap justify-content-between align-items-center gap-2">
            <div>
              <h2 class="h5 mb-1">{{ activeExamMeta.title }}</h2>
              <div class="small ef-text-secondary d-flex flex-wrap align-items-center gap-2">
                <span class="ef-chip ef-tone-accent">{{ activeExamMeta.examType }}</span>
                <span v-if="activeExamMeta.latestDate" class="ef-err-date-pill">
                  <i class="bi bi-calendar3" aria-hidden="true"></i>{{ formatErrDate(activeExamMeta.latestDate) }}
                </span>
                <span>{{ activeExamMeta.count }} wrong {{ activeExamMeta.count === 1 ? 'attempt' : 'attempts' }}</span>
              </div>
            </div>
            <button
              v-if="activeExamMeta.examId"
              id="errDeleteExamBtn"
              type="button"
              class="btn btn-outline-danger btn-sm ef-touch-target"
              title="Remove this test from your library, solutions & errors"
              @click="removeSelectedExam(activeExamMeta.examId, activeExamMeta.title)"
            >
              <i class="bi bi-trash3 me-1" aria-hidden="true"></i>Remove Test
            </button>
          </div>
        </div>
        <div v-for="group in groupedVisibleErrors" :key="group.key" class="ef-section-card">
          <button
            type="button"
            class="ef-accordion-btn px-3 py-2 d-flex justify-content-between align-items-center gap-2 ef-touch-target"
            :aria-expanded="isGroupOpen(group.key) ? 'true' : 'false'"
            @click="toggleGroup(group.key)"
          >
            <div class="d-flex flex-wrap align-items-center gap-2">
              <span class="ef-chip ef-tone-accent">{{ group.examType }}</span>
              <span class="fw-semibold">{{ group.examTitle }}</span>
              <span class="ef-chip" :style="subjectDotStyle(group.subject)">
                <span class="ef-chip-dot" :style="{ backgroundColor: subjectColor(group.subject) }" aria-hidden="true"></span>
                {{ group.subject || 'General' }}
              </span>
            </div>
            <div class="d-flex align-items-center gap-2 ef-text-secondary ef-tabular">
              <span>{{ group.items.length }} {{ group.items.length === 1 ? 'item' : 'items' }}</span>
              <i class="bi" :class="isGroupOpen(group.key) ? 'bi-chevron-up' : 'bi-chevron-down'" aria-hidden="true"></i>
            </div>
          </button>

          <div v-if="isGroupOpen(group.key)" class="d-flex flex-column gap-2 mt-2">
            <div
              v-for="err in group.items"
              :key="errKey(err)"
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
                  <span class="ef-chip" :class="statusToneClass(err.status)">{{ statusDisplay(err.status) }}</span>
                  <span
                    v-if="err.question?.low_confidence"
                    class="badge ef-badge-warn"
                    :title="(err.question?.parse_warnings && err.question.parse_warnings.length) ? err.question.parse_warnings.join('; ') : 'Parsed with low confidence during import'"
                  ><i class="bi bi-exclamation-triangle-fill me-1" aria-hidden="true"></i>Low Confidence</span>
                </div>
                <button
                  type="button"
                  class="btn btn-outline-secondary btn-sm ef-touch-target ef-err-expand-btn no-print"
                  :aria-expanded="isExpanded(errKey(err)) ? 'true' : 'false'"
                  @click="toggleExpand(errKey(err))"
                >
                  <i class="bi me-1" :class="isExpanded(errKey(err)) ? 'bi-chevron-up' : 'bi-sliders'" aria-hidden="true"></i>
                  <span>{{ isExpanded(errKey(err)) ? 'Hide tools' : 'Review tools' }}</span>
                </button>
              </div>

              <!-- Shared Context / Paragraph / DI Dataset / Graph -->
              <div v-if="errorGroup(err)" class="mb-3 ef-err-context-box" data-testid="error-shared-context">
                <div class="fw-semibold small text-uppercase text-muted mb-1">
                  {{ errorGroup(err).title || 'Shared Context / Paragraph / Dataset' }}
                </div>
                <ef-rich
                  :content="errorGroup(err).content || ''"
                  :content-format="errorGroup(err).content_format || 'md'"
                  :question-id="'err-grp-' + errKey(err) + '-' + (errorGroup(err).group_id || errorGroup(err).id)"
                  scope="group"
                  :figures="errorGroup(err).figures || []"
                />
              </div>

              <!-- Question Stem (always visible directly) -->
              <div class="mb-3">
                <ef-rich
                  :content="err.question?.text || ''"
                  :content-format="err.question?.content_format || 'plain'"
                  :question-id="'err-' + errKey(err)"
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
                        :question-id="'err-' + errKey(err) + '-opt-' + opt"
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
                  :question-id="'err-' + errKey(err) + '-model'"
                  scope="model_answer"
                  :figures="err.question?.figures || []"
                />
              </div>
              <div v-if="err.question?.explanation" class="p-3 rounded bg-body-tertiary border small mb-2">
                <div class="fw-semibold mb-1">Explanation</div>
                <ef-rich
                  :content="err.question.explanation"
                  :content-format="err.question?.content_format || 'plain'"
                  :question-id="'err-' + errKey(err) + '-exp'"
                  scope="explanation"
                  :figures="err.question?.figures || []"
                />
              </div>

              <div v-if="err.note && !isExpanded(errKey(err))" class="small ef-text-secondary mt-2">
                <strong>Note:</strong> {{ err.note }}
              </div>

              <!-- Collapsed Review Tools (Reason tags, Mastery status, Takeaway note, Overrides) -->
              <div v-if="isExpanded(errKey(err))" class="mt-3 pt-3 border-top no-print">
                <!-- Override Buttons -->
                <div class="d-flex flex-wrap gap-2 mb-3" v-if="err.response_id && err.attempt_id && (err.chosen_option || err.answer_text) && err.is_correct !== true">
                  <button
                    type="button"
                    class="btn btn-outline-success btn-sm ef-touch-target"
                    @click="overrideErrorGrade(err, true)"
                  >Mark my answer correct</button>
                  <button
                    v-if="isTypedErr(err) && (err.chosen_option || err.answer_text)"
                    type="button"
                    class="btn btn-outline-primary btn-sm ef-touch-target"
                    @click="acceptErrorAlternative(err)"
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
                        @click="err.reason_tag = (err.reason_tag === rt.label ? '' : rt.label); updateEntry(err)"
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
                      @update:modelValue="(st) => { err.status = st; updateEntry(err); }"
                    />
                  </div>
                </div>

                <!-- 1-Line Expanding Takeaway Note -->
                <div>
                  <label :for="'errNote-' + errKey(err)" class="visually-hidden">Write takeaway or mistake note</label>
                  <textarea
                    :id="'errNote-' + errKey(err)"
                    rows="1"
                    class="form-control ef-touch-target"
                    style="resize: vertical;"
                    placeholder="Add a takeaway (what to remember next time)..."
                    v-model="err.note"
                    @focus="$event.target.rows = 3"
                    @change="updateEntry(err)"
                  ></textarea>
                </div>
              </div>
              <div v-if="err.note" class="d-none d-print-block small mt-1">
                <strong>Note:</strong> {{ err.note }}
              </div>
            </div>
          </div>
        </div>

        <div v-if="visibleCount < scopedErrors.length" class="text-center py-2 no-print">
          <button type="button" class="btn btn-outline-secondary btn-sm ef-touch-target" @click="visibleCount += 25">
            Show More ({{ scopedErrors.length - visibleCount }} remaining)
          </button>
        </div>
      </div>

      <!-- FILTERS SLIDE-OVER SHEET -->
      <ef-sheet :open="filterSheetOpen" title="Filter Mistakes" subtitle="Narrow down by subject, reason, topic path, tag, year, or source." @close="filterSheetOpen = false">
        <div class="d-flex flex-column gap-3">
          <div>
            <label for="errFilterSubject" class="form-label small fw-semibold mb-1">Subject</label>
            <select id="errFilterSubject" aria-label="Filter by subject" class="form-select ef-touch-target" v-model="filterSubject" @change="loadErrors">
              <option value="">All Subjects</option>
              <option v-for="s in availableSubjects" :key="s" :value="s">{{ s }}</option>
            </select>
          </div>
          <div>
            <label for="errFilterReason" class="form-label small fw-semibold mb-1">Reason tag</label>
            <select id="errFilterReason" aria-label="Filter by reason tag" class="form-select ef-touch-target" v-model="filterTag" @change="loadErrors">
              <option value="">All Reason Tags</option>
              <option v-for="tag in reasonTags" :key="tag" :value="tag">{{ tag }}</option>
            </select>
          </div>
          <div>
            <label for="errFilterStatus" class="form-label small fw-semibold mb-1">Mastery status</label>
            <select id="errFilterStatus" aria-label="Filter by mastery status" class="form-select ef-touch-target" v-model="filterStatus" @change="loadErrors">
              <option value="">All Status</option>
              <option value="Unresolved">To practice</option>
              <option value="Revised">Revising (Revised)</option>
              <option value="Mastered">Mastered</option>
            </select>
          </div>
          <div>
            <label for="errFilterTopicPath" class="form-label small fw-semibold mb-1">Topic path</label>
            <input id="errFilterTopicPath" type="text" aria-label="Filter by topic path" class="form-control ef-touch-target" placeholder="e.g. Deep Learning / CNN" v-model="filterTopicPath" @input="loadErrors" />
          </div>
          <div>
            <label for="errFilterQTag" class="form-label small fw-semibold mb-1">Question tag</label>
            <input id="errFilterQTag" type="text" aria-label="Filter by question tag" class="form-control ef-touch-target" placeholder="e.g. optimizer" v-model="filterQTag" @input="loadErrors" />
          </div>
          <div class="row g-2">
            <div class="col-4">
              <label for="errFilterYear" class="form-label small fw-semibold mb-1">Year</label>
              <input id="errFilterYear" type="number" aria-label="Filter by year" class="form-control ef-touch-target" placeholder="Year" v-model="filterYear" @input="loadErrors" />
            </div>
            <div class="col-8">
              <label for="errFilterSource" class="form-label small fw-semibold mb-1">Source</label>
              <input id="errFilterSource" type="text" aria-label="Filter by source" class="form-control ef-touch-target" placeholder="Source filter" v-model="filterSource" @input="loadErrors" />
            </div>
          </div>
          <div class="d-flex gap-2 pt-2 border-top">
            <button type="button" class="btn btn-ef-primary ef-touch-target" @click="filterSheetOpen = false; loadErrors()">Apply Filters</button>
            <button type="button" class="btn btn-outline-secondary ef-touch-target" @click="clearAllFilters(); filterSheetOpen = false">Reset</button>
          </div>
        </div>
      </ef-sheet>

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
                <h2 class="modal-title h5 fw-bold mb-0">Quick Review ({{ flashIdx + 1 }} of {{ scopedErrors.length }})</h2>
                <div class="ef-text-secondary">{{ activeFlashErr.exam_title }} &middot; {{ activeFlashErr.question?.subject || 'General' }}</div>
              </div>
              <button type="button" class="btn-close" aria-label="Close review mode" @click="closeFlashReview"></button>
            </div>
            <div class="modal-body">
              <div v-if="errorGroup(activeFlashErr)" class="mb-3 p-3 rounded-3 border bg-body-tertiary" data-testid="flash-shared-context">
                <div class="fw-semibold small text-uppercase text-muted mb-1">
                  {{ errorGroup(activeFlashErr).title || 'Shared Context / Paragraph / Dataset' }}
                </div>
                <ef-rich
                  :content="errorGroup(activeFlashErr).content || ''"
                  :content-format="errorGroup(activeFlashErr).content_format || 'md'"
                  :question-id="'flash-grp-' + errKey(activeFlashErr) + '-' + (errorGroup(activeFlashErr).group_id || errorGroup(activeFlashErr).id)"
                  scope="group"
                  :figures="errorGroup(activeFlashErr).figures || []"
                />
              </div>
              <ef-rich
                :content="activeFlashErr.question?.text || ''"
                :content-format="activeFlashErr.question?.content_format || 'plain'"
                :question-id="'flash-' + errKey(activeFlashErr)"
                scope="stem"
                :figures="activeFlashErr.question?.figures || []"
              />
              <div v-if="activeFlashErr.question?.image_path && !(activeFlashErr.question?.text || '').includes('fig:')" class="mt-2 text-center">
                <img :src="'/uploads/' + activeFlashErr.question.image_path" class="img-fluid rounded border" style="max-height: 320px;" alt="Question diagram" />
              </div>

              <div class="mt-3">
                <button
                  v-if="!flashRevealed"
                  type="button"
                  class="btn btn-ef-primary ef-touch-target"
                  @click="flashRevealed = true"
                >Reveal Answer &amp; Explanation (Space)</button>
                <div v-else class="p-3 rounded-3 border bg-body-tertiary">
                  <div class="d-flex flex-wrap gap-2 mb-2 small">
                    <span v-if="activeFlashErr.chosen_option || activeFlashErr.answer_text" class="ef-chip ef-mono" :class="activeFlashErr.is_correct === true ? 'ef-tone-success' : 'ef-tone-danger'">Your answer: {{ activeFlashErr.chosen_option || activeFlashErr.answer_text }}</span>
                    <span class="ef-chip ef-tone-success ef-mono">Correct: {{ formatAcceptedErr(activeFlashErr) }}</span>
                  </div>
                  <ef-rich
                    v-if="activeFlashErr.question?.explanation"
                    :content="activeFlashErr.question.explanation"
                    :content-format="activeFlashErr.question?.content_format || 'plain'"
                    :question-id="'flash-exp-' + activeFlashErr.id"
                    scope="explanation"
                    :figures="activeFlashErr.question?.figures || []"
                  />
                </div>
              </div>
            </div>
            <div class="modal-footer justify-content-between flex-wrap gap-2">
              <div class="d-flex gap-2">
                <button type="button" class="btn btn-outline-secondary btn-sm ef-touch-target" :disabled="flashIdx === 0" @click="stepFlash(-1)">Prev</button>
                <button type="button" class="btn btn-outline-secondary btn-sm ef-touch-target" :disabled="flashIdx >= scopedErrors.length - 1" @click="stepFlash(1)">Next</button>
              </div>
              <div class="d-flex gap-2">
                <button type="button" class="btn btn-outline-warning btn-sm ef-touch-target" @click="markFlashStatus('Revised')">Still hard (H)</button>
                <button type="button" class="btn btn-ef-primary btn-sm ef-touch-target" @click="markFlashStatus('Mastered')">Got it (G)</button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  `,

  setup() {
    const { ref, reactive, computed, onMounted, onUnmounted, nextTick } = Vue;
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
    const filterSheetOpen = ref(false);
    const coachStep = ref(0);
    const loading = ref(true);
    const errors = ref([]);
    const selectedExamKey = ref("");
    const testSearchText = ref("");
    const errSortOrder = ref("newest");
    const visibleCount = ref(25);
    const errListRef = ref(null);
    const expandedIds = reactive({});
    const openGroups = reactive({});

    // Quick Review flashcard state
    const flashOpen = ref(false);
    const flashIdx = ref(0);
    const flashRevealed = ref(false);

    function formatErrDate(isoStr) {
      if (!isoStr) return "";
      const dt = new Date(isoStr);
      if (Number.isNaN(dt.getTime())) return "";
      try {
        return new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric", year: "numeric" }).format(dt);
      } catch (_) {
        return isoStr.slice(0, 10);
      }
    }

    const availableExams = computed(() => {
      const map = new Map();
      for (const e of errors.value) {
        const key = String(e.exam_id || e.exam_title || "exam");
        const ts = Date.parse(e.created_at || "") || 0;
        if (!map.has(key)) {
          map.set(key, {
            key,
            examId: e.exam_id || null,
            title: e.exam_title || "Test",
            examType: e.exam_type || "Mock",
            count: 0,
            unresolvedCount: 0,
            revisedCount: 0,
            masteredCount: 0,
            latestMs: ts,
            latestDate: e.created_at || null,
          });
        }
        const entry = map.get(key);
        entry.count += 1;
        if (e.status === "Mastered") entry.masteredCount += 1;
        else if (e.status === "Revised") entry.revisedCount += 1;
        else entry.unresolvedCount += 1;
        if (ts > entry.latestMs) {
          entry.latestMs = ts;
          entry.latestDate = e.created_at || entry.latestDate;
        }
      }
      const dir = errSortOrder.value === "oldest" ? 1 : -1;
      return Array.from(map.values()).sort((a, b) => {
        if (b.latestMs !== a.latestMs) return (a.latestMs - b.latestMs) * dir;
        return ((Number(a.examId) || 0) - (Number(b.examId) || 0)) * dir;
      });
    });

    function selectExamCard(key) {
      selectedExamKey.value = key;
      visibleCount.value = 25;
      Vue.nextTick(() => {
        const el = errListRef.value;
        if (el && typeof el.scrollIntoView === "function") {
          el.scrollIntoView({ behavior: "smooth", block: "nearest" });
        }
      });
    }

    const filteredAvailableExams = computed(() => {
      const q = testSearchText.value.trim().toLowerCase();
      if (!q) return availableExams.value;
      return availableExams.value.filter((ex) => `${ex.title || ""} ${ex.examType || ""} ${formatErrDate(ex.latestDate)}`.toLowerCase().includes(q));
    });

    const activeExamMeta = computed(() => {
      if (!selectedExamKey.value || selectedExamKey.value === "__all__") return null;
      return availableExams.value.find((ex) => ex.key === selectedExamKey.value) || null;
    });

    const scopedErrors = computed(() => {
      const base = (!selectedExamKey.value || selectedExamKey.value === "__all__")
        ? [...errors.value]
        : errors.value.filter((e) => String(e.exam_id || e.exam_title || "exam") === selectedExamKey.value);
      const dir = errSortOrder.value === "oldest" ? 1 : -1;
      return base.sort((a, b) => {
        const ta = Date.parse(a.created_at || "") || 0;
        const tb = Date.parse(b.created_at || "") || 0;
        if (ta !== tb) return (ta - tb) * dir;
        return ((Number(a.id || a.question_id) || 0) - (Number(b.id || b.question_id) || 0)) * dir;
      });
    });

    const visibleErrors = computed(() => scopedErrors.value.slice(0, visibleCount.value));

    const typeOptions = [
      { id: "all", label: "All" },
      { id: "1h", label: "1h" },
      { id: "2h", label: "2h" },
      { id: "3h", label: "3h" },
    ];

    const reasonMeta = [
      { label: "Concept gap", icon: "bi-book" },
      { label: "Silly mistake", icon: "bi-lightning" },
      { label: "Calculation error", icon: "bi-calculator" },
      { label: "Time pressure", icon: "bi-stopwatch" },
      { label: "Guess", icon: "bi-dice-3" },
    ];
    const reasonTags = reasonMeta.map((r) => r.label);

    const statusSteps = [
      { id: "Unresolved", label: "To practice" },
      { id: "Revised", label: "Revising" },
      { id: "Mastered", label: "Mastered" },
    ];

    const SUBJECT_PALETTE = [
      "var(--ef-subj-1)", "var(--ef-subj-2)", "var(--ef-subj-3)", "var(--ef-subj-4)",
      "var(--ef-subj-5)", "var(--ef-subj-6)", "var(--ef-subj-7)", "var(--ef-subj-8)",
    ];
    function subjectColor(subj) {
      const s = String(subj || "General");
      let h = 0;
      for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0;
      return SUBJECT_PALETTE[h % SUBJECT_PALETTE.length];
    }
    function subjectDotStyle(subj) {
      return { borderColor: subjectColor(subj) };
    }

    const OPTION_LETTERS = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"];
    const TYPED_QTYPES = new Set(["numerical", "tita", "fill_blank"]);

    const statusCounts = computed(() => {
      let unresolved = 0;
      let revised = 0;
      let mastered = 0;
      for (const e of scopedErrors.value) {
        if (e.status === "Mastered") mastered += 1;
        else if (e.status === "Revised") revised += 1;
        else unresolved += 1;
      }
      return { all: scopedErrors.value.length, unresolved, revised, mastered };
    });

    const headerSubtitle = computed(() => {
      const n = unresolvedCount.value;
      if (n === 0) return "Every wrong question in this view is mastered.";
      if (activeExamMeta.value) return `${n} wrong attempt${n === 1 ? "" : "s"} in this test`;
      return `You have ${n} wrong attempt${n === 1 ? "" : "s"} across your tests`;
    });

    const activeSheetFilterCount = computed(() => {
      let c = 0;
      if (filterSubject.value) c += 1;
      if (filterTag.value) c += 1;
      if (filterTopicPath.value.trim()) c += 1;
      if (filterQTag.value.trim()) c += 1;
      if (String(filterYear.value || "").trim()) c += 1;
      if (filterSource.value.trim()) c += 1;
      return c;
    });

    const overflowMenuItems = computed(() => [
      { label: "Export Printable PDF", icon: "bi-printer", onClick: exportPrintPdf },
      { label: "Quick Review Mode", icon: "bi-card-checklist", onClick: startFlashReview },
    ]);

    const groupedVisibleErrors = computed(() => {
      const map = new Map();
      for (const e of visibleErrors.value) {
        const examTitle = e.exam_title || "Exam";
        const subj = e.question?.subject || "General";
        const key = `${e.exam_type || ""}::${examTitle}::${subj}`;
        if (!map.has(key)) {
          map.set(key, { key, examType: e.exam_type || "Mock", examTitle, subject: subj, items: [] });
        }
        map.get(key).items.push(e);
      }
      return Array.from(map.values());
    });

    const activeFlashErr = computed(() => {
      if (!scopedErrors.value.length) return null;
      return scopedErrors.value[flashIdx.value % scopedErrors.value.length];
    });

    function syncSelectedExam() {
      const exams = availableExams.value;
      if (!exams.length) {
        selectedExamKey.value = "";
        return;
      }
      if (selectedExamKey.value === "__all__") {
        if (exams.length === 1) selectedExamKey.value = exams[0].key;
        return;
      }
      if (!selectedExamKey.value || !exams.some((ex) => ex.key === selectedExamKey.value)) {
        selectedExamKey.value = exams[0].key;
      }
    }

    function isGroupOpen(key) {
      const explicit = openGroups[key];
      if (explicit !== undefined) return Boolean(explicit);
      const first = groupedVisibleErrors.value[0];
      return Boolean(first && first.key === key);
    }

    function toggleGroup(key) {
      openGroups[key] = !isGroupOpen(key);
    }

    function isExpanded(id) {
      return Boolean(expandedIds[id]);
    }

    function toggleExpand(id) {
      expandedIds[id] = !expandedIds[id];
    }

    function plainPreview(txt) {
      return String(txt || "").replace(/[#*`>$\\]/g, " ").replace(/\s+/g, " ").trim() || "Untitled question";
    }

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

    function setStatusChip(st) {
      filterStatus.value = st;
      loadErrors();
    }

    function clearAllFilters() {
      filterStatus.value = "";
      filterSubject.value = "";
      filterTag.value = "";
      filterTopicPath.value = "";
      filterQTag.value = "";
      filterYear.value = "";
      filterSource.value = "";
      searchText.value = "";
      testSearchText.value = "";
      dueTodayOnly.value = false;
      loadErrors();
    }

    async function removeSelectedExam(examId, examTitle) {
      if (!examId) return;
      try {
        await api.del(`/api/exams/${examId}`);
        if (store.user?.id && typeof localDb !== "undefined" && localDb.clearSwrCache) {
          await localDb.clearSwrCache(store.user.id);
        }
        selectedExamKey.value = "";
        store.toast(`Removed "${examTitle || "test"}" everywhere.`, "info", async () => {
          await api.post(`/api/exams/${examId}/restore`, {});
          if (store.user?.id && typeof localDb !== "undefined" && localDb.clearSwrCache) {
            await localDb.clearSwrCache(store.user.id);
          }
          await loadErrors();
        });
        await loadErrors();
      } catch (e) {
        store.toast(e.message, "error");
      }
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
      const ans = err?.chosen_option || err?.answer_text;
      if (!q?.id || !ans) return;
      try {
        const parts = String(ans).split(/\s*;;\s*/);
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

    const unresolvedCount = computed(() => scopedErrors.value.filter((e) => e.status !== "Mastered").length);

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
          syncSelectedExam();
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
        syncSelectedExam();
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

    function errKey(err) {
      if (!err) return "";
      return err.id ? String(err.id) : `q-${err.question_id}`;
    }

    async function updateEntry(err) {
      try {
        if (err.id) {
          await api.patch(`/api/errors/${err.id}`, {
            reason_tag: err.reason_tag,
            status: err.status,
            note: err.note,
          });
        } else if (err.question_id) {
          const res = await api.patch(`/api/errors/question/${err.question_id}`, {
            reason_tag: err.reason_tag,
            status: err.status,
            note: err.note,
          });
          if (res?.error_entry?.id) err.id = res.error_entry.id;
        }
        store.toast("Mistake note saved.", "success");
      } catch (e) {
        store.toast(e.message, "error");
      }
    }

    async function startRetryQuiz() {
      if (loading.value) return;
      const active = scopedErrors.value.filter((e) => e.status !== "Mastered");
      const ids = active.filter((e) => Boolean(e.id)).map((e) => e.id);
      const qIds = active.filter((e) => (!e.id || e.is_starred) && Boolean(e.question_id)).map((e) => e.question_id);
      if (ids.length === 0 && qIds.length === 0) return;
      try {
        const res = await api.post("/api/errors/retry", { error_ids: ids, question_ids: qIds });
        router.push(`/exam/${res.attempt_id}`);
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    function exportPrintPdf() {
      window.print();
    }

    function startFlashReview() {
      if (loading.value || !scopedErrors.value.length) return;
      flashIdx.value = 0;
      flashRevealed.value = false;
      flashOpen.value = true;
    }

    function closeFlashReview() {
      flashOpen.value = false;
    }

    function stepFlash(delta) {
      const next = flashIdx.value + delta;
      if (next >= 0 && next < scopedErrors.value.length) {
        flashIdx.value = next;
        flashRevealed.value = false;
      }
    }

    async function markFlashStatus(st) {
      const err = activeFlashErr.value;
      if (!err) return;
      err.status = st;
      await updateEntry(err);
      if (flashIdx.value < scopedErrors.value.length - 1) stepFlash(1);
      else closeFlashReview();
    }

    function onFlashKey(e) {
      if (!flashOpen.value) return;
      if (e.key === "Escape") { e.preventDefault(); closeFlashReview(); }
      else if (e.key === " ") { e.preventDefault(); flashRevealed.value = true; }
      else if (e.key === "g" || e.key === "G") { markFlashStatus("Mastered"); }
      else if (e.key === "h" || e.key === "H") { markFlashStatus("Revised"); }
      else if (e.key === "ArrowRight" || e.key === "j") { stepFlash(1); }
      else if (e.key === "ArrowLeft" || e.key === "k") { stepFlash(-1); }
    }

    function dismissCoach() {
      coachStep.value = 0;
      try { localStorage.setItem("ef_coach_errors_v1", "1"); } catch (_) {}
    }

    onMounted(() => {
      try {
        if (!localStorage.getItem("ef_coach_errors_v1")) coachStep.value = 1;
      } catch (_) {}
      window.addEventListener("keydown", onFlashKey);
      loadErrors();
    });

    function errorGroup(err) {
      if (!err) return null;
      if (err.group && (err.group.content || "").trim()) return err.group;
      const q = err.question;
      const p = (q?.passage || "").trim();
      if (!p) return null;
      return {
        id: q.group_id || `p-${errKey(err)}`,
        group_id: q.group_id || `p-${errKey(err)}`,
        title: "",
        content: p,
        content_format: q.content_format || "md",
        figures: [],
      };
    }

    onUnmounted(() => {
      window.removeEventListener("keydown", onFlashKey);
    });

    return {
      activeType,
      typeOptions,
      dueTodayOnly,
      searchText,
      filterSubject,
      filterTag,
      filterStatus,
      filterTopicPath,
      filterQTag,
      filterYear,
      filterSource,
      filterSheetOpen,
      coachStep,
      dismissCoach,
      loading,
      errors,
      selectedExamKey,
      testSearchText,
      errSortOrder,
      formatErrDate,
      availableExams,
      filteredAvailableExams,
      activeExamMeta,
      selectExamCard,
      removeSelectedExam,
      scopedErrors,
      visibleCount,
      visibleErrors,
      groupedVisibleErrors,
      statusCounts,
      headerSubtitle,
      activeSheetFilterCount,
      overflowMenuItems,
      errListRef,
      reasonMeta,
      reasonTags,
      statusSteps,
      availableSubjects,
      unresolvedCount,
      subjectColor,
      subjectDotStyle,
      isGroupOpen,
      toggleGroup,
      isExpanded,
      toggleExpand,
      plainPreview,
      statusDisplay,
      statusToneClass,
      setStatusChip,
      clearAllFilters,
      loadErrors,
      updateEntry,
      startRetryQuiz,
      exportPrintPdf,
      questionOptionKeys,
      errorOptionClass,
      errorGroup,
      errKey,
      isTypedErr,
      formatAcceptedErr,
      overrideErrorGrade,
      acceptErrorAlternative,
      flashOpen,
      flashIdx,
      flashRevealed,
      activeFlashErr,
      startFlashReview,
      closeFlashReview,
      stepFlash,
      markFlashStatus,
    };
  },
};
if (typeof window !== "undefined") window.ErrorNotebookView = ErrorNotebookView;
