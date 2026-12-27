/* Error Analysis — Date Timeline of Mistake Days + Filters Sheet + Inline Accordion & Quick Review */

const ErrorNotebookView = {
  components: typeof window !== "undefined" && window.EfErrorQuestionCard
    ? { "ef-error-question-card": window.EfErrorQuestionCard }
    : {},
  template: `
    <div id="errorsRoot" class="pb-5">
      <ef-page-header
        title="Error Analysis"
        :description="headerSubtitle"
        help-tip="Browse mistake days chronologically, jump to Day summary rules/takeaways, or open any exam card to review mistakes, starred items, and skipped questions."
        :overflow-items="overflowMenuItems"
        class="no-print"
      >
        <template #actions>
          <div class="d-flex flex-wrap align-items-center gap-2">
            <select
              v-if="timelineDays.length > 0"
              id="errExamSortSelect"
              aria-label="Sort tests by date"
              class="form-select ef-touch-target"
              style="width: auto;"
              v-model="errSortOrder"
            >
              <option value="newest">Newest first</option>
              <option value="oldest">Oldest first</option>
            </select>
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
          </div>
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
          <span v-if="coachStep === 1">Click any status chip or open <strong>Filters</strong> to focus on weak subjects.</span>
          <span v-else-if="coachStep === 2">Click any exam card to inspect its Mistakes, Starred, and Skipped tabs, or open <strong>Day summary</strong> for rules &amp; notes.</span>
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

      <!-- Calm Controls Row + Mini Calendar -->
      <div class="ef-err-toolbar-card mb-3 p-3 no-print">
        <div class="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-2">
          <div class="d-flex flex-wrap align-items-center gap-2">
            <ef-segmented
              :options="typeOptions"
              :model-value="activeType"
              aria-label="Filter by exam length"
              @update:modelValue="(v) => { activeType = v; loadAll(); }"
            />
            <ef-filter-chip
              label="Revise today"
              :active="dueTodayOnly"
              @click="dueTodayOnly = !dueTodayOnly; loadErrors()"
            />
            <button
              v-if="selectedCalDay"
              type="button"
              class="ef-chip ef-tone-accent border-0"
              @click="selectedCalDay = ''; fromDate = ''; toDate = ''; loadDays(true)"
            >
              Day: {{ selectedCalDay }} <i class="bi bi-x-lg ms-1" aria-hidden="true"></i>
            </button>
          </div>
          <button
            type="button"
            class="btn btn-outline-secondary btn-sm"
            :aria-expanded="calExpanded ? 'true' : 'false'"
            @click="calExpanded = !calExpanded"
          >
            <i class="bi bi-calendar3 me-1" aria-hidden="true"></i>{{ calExpanded ? 'Hide calendar' : monthLabel }}
          </button>
        </div>

        <div class="d-flex flex-wrap align-items-center gap-2">
          <div class="flex-grow-1" style="min-width: 220px;">
            <label for="errSearchInput" class="visually-hidden">Search question or note</label>
            <input
              id="errSearchInput"
              type="search"
              aria-label="Search question or note"
              class="form-control ef-touch-target"
              placeholder="Search tests, mistakes, keys, explanations, or notes..."
              v-model="searchText"
              @input="onSearchInput"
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

        <!-- Mini Calendar -->
        <div v-if="calExpanded" data-testid="errors-mini-calendar" class="ef-cal-mini mt-3">
          <div class="d-flex justify-content-between align-items-center mb-2">
            <div class="d-flex align-items-center gap-2">
              <button type="button" class="btn btn-outline-secondary btn-sm" aria-label="Previous month" @click="shiftMonth(-1)">
                <i class="bi bi-chevron-left" aria-hidden="true"></i>
              </button>
              <strong class="small">{{ monthLabel }}</strong>
              <button type="button" class="btn btn-outline-secondary btn-sm" aria-label="Next month" @click="shiftMonth(1)">
                <i class="bi bi-chevron-right" aria-hidden="true"></i>
              </button>
            </div>
            <div class="d-flex flex-wrap gap-2 small text-muted">
              <span class="d-inline-flex align-items-center gap-1"><span class="ef-cal-dot ef-cal-dot--err"></span>Mistakes</span>
              <span class="d-inline-flex align-items-center gap-1"><span class="ef-cal-dot ef-cal-dot--star"></span>Star</span>
              <span class="d-inline-flex align-items-center gap-1"><span class="ef-cal-dot ef-cal-dot--note"></span>Note</span>
            </div>
          </div>
          <div class="ef-cal-grid" role="region" :aria-label="'Mistakes calendar for ' + monthLabel">
            <div class="ef-cal-dow" v-for="dow in ['Mon','Tue','Wed','Thu','Fri','Sat','Sun']" :key="dow">{{ dow }}</div>
            <div v-for="blank in calendarLeadingBlanks" :key="'b-' + blank" class="ef-cal-empty" aria-hidden="true"></div>
            <button
              v-for="cell in calendarCells"
              :key="cell.date"
              type="button"
              class="ef-cal-day"
              :class="{ 'is-selected': selectedCalDay === cell.date, 'has-activity': cell.hasActivity }"
              :aria-label="cell.ariaLabel"
              @click="pickCalendarDay(cell.date)"
            >
              <span class="ef-cal-num">{{ cell.day }}</span>
              <span class="ef-cal-dots" aria-hidden="true">
                <span v-if="cell.has_errors" class="ef-cal-dot ef-cal-dot--err"></span>
                <span v-if="cell.has_stars" class="ef-cal-dot ef-cal-dot--star"></span>
                <span v-if="cell.has_note" class="ef-cal-dot ef-cal-dot--note"></span>
              </span>
            </button>
          </div>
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
        v-else-if="errors.length === 0 && displayDays.length === 0"
        kind="errors"
        title="No mistakes found"
        description="Nice work — either this filter is clear or you have already mastered these questions."
        :primary-label="activeSheetFilterCount || filterStatus || searchText || dueTodayOnly || selectedCalDay ? 'Clear all filters' : ''"
        @primary="clearAllFilters"
      />

      <template v-else>
        <!-- TIMELINE OF MISTAKE DAYS -->
        <section v-if="displayDays.length > 0 && !isMistakeFilterActive" id="errDaysTimeline" class="mb-4 no-print" aria-label="Mistake days timeline">
          <div v-for="day in displayDays" :key="day.date" :data-date="day.date" class="ef-day-group mb-4">
            <div class="ef-day-group-hdr">
              <div>
                <div class="d-flex flex-wrap align-items-center gap-2">
                  <h2 class="h5 mb-0">{{ day.heading }}</h2>
                  <span class="ef-chip ef-tone-accent ef-tabular">{{ day.takeaway_count || 0 }} takeaways</span>
                </div>
                <div class="d-flex flex-wrap gap-1 mt-2">
                  <span class="ef-chip ef-tone-danger ef-tabular">{{ day.counts?.wrong || 0 }} Mistakes</span>
                  <span v-if="(day.counts?.starred || 0) > 0" class="ef-chip ef-tone-warning ef-tabular">{{ day.counts.starred }} Starred</span>
                  <span class="ef-chip ef-tone-neutral ef-tabular">Skipped: {{ day.counts?.skipped || 0 }}</span>
                </div>
                <div v-if="day.note_preview" class="small text-muted mt-1">
                  <i class="bi bi-journal-text me-1" aria-hidden="true"></i>{{ day.note_preview }}
                </div>
              </div>
              <div class="d-flex flex-wrap align-items-center gap-2">
                <button
                  type="button"
                  class="btn btn-outline-primary btn-sm ef-touch-target"
                  @click="practiceDay(day.date)"
                >
                  <i class="bi bi-arrow-repeat me-1" aria-hidden="true"></i>Practice day
                </button>
                <router-link :to="'/day/' + day.date" class="btn btn-outline-secondary btn-sm ef-touch-target d-inline-flex align-items-center">
                  Day summary
                </router-link>
              </div>
            </div>

            <div v-if="(day.exam_cards || []).length === 0" class="border rounded p-3 small text-muted bg-body-tertiary">
              Starred items from earlier tests are collected in
              <router-link :to="'/day/' + day.date" class="fw-semibold text-decoration-none">Day summary</router-link>.
            </div>

            <div v-else id="errTestCardsGrid" class="ef-err-test-grid">
              <article
                v-for="card in day.exam_cards"
                :key="'err-card-' + card.attempt_id"
                class="ef-err-test-card"
              >
                <div class="ef-err-test-card-head">
                  <div class="d-flex flex-wrap align-items-center gap-1">
                    <span v-if="card.time" class="ef-err-date-pill"><i class="bi bi-clock" aria-hidden="true"></i> {{ card.time }}</span>
                    <span class="ef-chip ef-tone-accent">{{ card.type }}</span>
                    <span v-if="card.is_retry" class="ef-chip ef-tone-info">Retry</span>
                  </div>
                  <button
                    v-if="card.exam_id"
                    type="button"
                    class="ef-err-card-del-btn"
                    :aria-label="'Delete test ' + card.title"
                    title="Delete this test everywhere"
                    @click.stop="removeSelectedExam(card.exam_id, card.title)"
                  >
                    <i class="bi bi-trash3" aria-hidden="true"></i>
                    <span class="d-none d-sm-inline">Delete</span>
                  </button>
                </div>
                <div
                  role="button"
                  tabindex="0"
                  class="ef-err-test-card-btn"
                  @click="openAttemptMistakes(card)"
                  @keydown.enter.prevent="openAttemptMistakes(card)"
                  @keydown.space.prevent="openAttemptMistakes(card)"
                >
                  <div class="ef-err-test-card-title ef-line-clamp-2">{{ card.title }}</div>
                  <div class="d-flex flex-wrap gap-1 mb-2">
                    <span class="ef-chip ef-tone-danger ef-tabular">{{ card.wrong || 0 }} Mistakes</span>
                    <span v-if="(card.starred || 0) > 0" class="ef-chip ef-tone-warning ef-tabular">{{ card.starred }} Starred</span>
                  </div>
                  <div class="ef-err-card-cta">
                    <span>Open mistakes &rarr;</span>
                  </div>
                </div>
                <div class="ef-sol-card-actions">
                  <button type="button" class="btn btn-ef-primary btn-sm flex-grow-1" @click.stop="openAttemptMistakes(card)">Open mistakes</button>
                  <button type="button" class="btn btn-outline-secondary btn-sm flex-grow-1" @click.stop="$router.push('/solutions/' + card.attempt_id)">Open solutions</button>
                </div>
              </article>
            </div>
          </div>

          <div v-if="hasMoreDays" class="text-center mt-2">
            <button type="button" class="btn btn-outline-secondary btn-sm" :disabled="loadingMoreDays" @click="loadMoreDays">
              {{ loadingMoreDays ? 'Loading...' : 'Load earlier month' }}
            </button>
          </div>
        </section>

        <!-- Filtered / Inline Mistake Accordion List (keeps inline filters + reachability working smoothly) -->
        <div v-if="groupedVisibleErrors.length > 0" id="errMistakesPanel" ref="errListRef" class="d-flex flex-column gap-3">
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
              <ef-error-question-card
                v-for="err in group.items"
                :key="errKey(err)"
                :err="err"
                :err-key-str="errKey(err)"
                :group="errorGroup(err)"
                :expanded="isExpanded(errKey(err))"
                :show-review-tools="true"
                @toggle-expand="toggleExpand"
                @update-entry="updateEntry"
                @override-grade="overrideErrorGrade"
                @accept-alternative="acceptErrorAlternative"
              />
            </div>
          </div>

          <div v-if="visibleCount < scopedErrors.length" class="text-center py-2 no-print">
            <button type="button" class="btn btn-outline-secondary btn-sm ef-touch-target" @click="visibleCount += 25">
              Show More ({{ scopedErrors.length - visibleCount }} remaining)
            </button>
          </div>
        </div>
      </template>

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
    const errSortOrder = ref("newest");
    const visibleCount = ref(25);
    const errListRef = ref(null);
    const expandedIds = reactive({});
    const openGroups = reactive({});

    // Timeline & mini calendar state
    const timelineDays = ref([]);
    const hasMoreDays = ref(false);
    const nextCursor = ref(null);
    const loadingMoreDays = ref(false);
    const selectedCalDay = ref("");
    const fromDate = ref("");
    const toDate = ref("");
    const calExpanded = ref(false);
    const activeMonth = ref(new Date().toISOString().slice(0, 7));
    const calDaysMap = ref({});
    let _calAutoInit = false;
    let _searchDebounce = null;

    // Quick Review flashcard state
    const flashOpen = ref(false);
    const flashIdx = ref(0);
    const flashRevealed = ref(false);

    const typeOptions = [
      { id: "all", label: "All" },
      { id: "1h", label: "1h" },
      { id: "2h", label: "2h" },
      { id: "3h", label: "3h" },
    ];
    const reasonTags = ["Concept gap", "Silly mistake", "Calculation error", "Time pressure", "Guess"];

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

    const isMistakeFilterActive = computed(() => Boolean(
      filterStatus.value || filterSubject.value || filterTag.value || filterTopicPath.value.trim()
      || filterQTag.value.trim() || String(filterYear.value || "").trim() || filterSource.value.trim()
      || searchText.value.trim() || dueTodayOnly.value
    ));

    const displayDays = computed(() => {
      const list = [...timelineDays.value];
      if (errSortOrder.value === "oldest") {
        return list.reverse().map((d) => ({ ...d, exam_cards: [...(d.exam_cards || [])].reverse() }));
      }
      return list;
    });

    const monthLabel = computed(() => {
      const [y, m] = String(activeMonth.value || "2026-01").split("-").map(Number);
      try {
        return new Intl.DateTimeFormat("en-US", { month: "long", year: "numeric" }).format(new Date(Date.UTC(y, (m || 1) - 1, 1)));
      } catch (_) {
        return activeMonth.value;
      }
    });

    const calendarLeadingBlanks = computed(() => {
      const [y, m] = String(activeMonth.value || "2026-01").split("-").map(Number);
      return (new Date(Date.UTC(y, (m || 1) - 1, 1)).getUTCDay() + 6) % 7;
    });

    const calendarCells = computed(() => {
      const [y, m] = String(activeMonth.value || "2026-01").split("-").map(Number);
      const total = new Date(Date.UTC(y, m, 0)).getUTCDate();
      const cells = [];
      for (let d = 1; d <= total; d++) {
        const ymd = `${y}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
        const info = calDaysMap.value[ymd] || {};
        const parts = [];
        if (info.has_errors) parts.push("mistakes");
        if (info.has_stars) parts.push("stars");
        if (info.has_note) parts.push("note");
        cells.push({
          day: d,
          date: ymd,
          has_errors: Boolean(info.has_errors),
          has_stars: Boolean(info.has_stars),
          has_note: Boolean(info.has_note),
          hasActivity: parts.length > 0,
          ariaLabel: parts.length ? `${d} ${monthLabel.value} (${ymd}): ${parts.join(", ")}` : `${d} ${monthLabel.value} (${ymd}): no mistakes`,
        });
      }
      return cells;
    });

    const scopedErrors = computed(() => {
      const dir = errSortOrder.value === "oldest" ? 1 : -1;
      return [...errors.value].sort((a, b) => {
        const ta = Date.parse(a.created_at || "") || 0;
        const tb = Date.parse(b.created_at || "") || 0;
        if (ta !== tb) return (ta - tb) * dir;
        return ((Number(a.id || a.question_id) || 0) - (Number(b.id || b.question_id) || 0)) * dir;
      });
    });

    const visibleErrors = computed(() => scopedErrors.value.slice(0, visibleCount.value));

    const statusCounts = computed(() => {
      let unresolved = 0;
      let revised = 0;
      let mastered = 0;
      for (const e of errors.value) {
        if (e.status === "Mastered") mastered += 1;
        else if (e.status === "Revised") revised += 1;
        else unresolved += 1;
      }
      return { all: errors.value.length, unresolved, revised, mastered };
    });

    const unresolvedCount = computed(() => errors.value.filter((e) => e.status !== "Mastered").length);

    const headerSubtitle = computed(() => {
      const n = unresolvedCount.value;
      if (n === 0) return "Every wrong question in this view is mastered.";
      return `You have ${n} wrong attempt${n === 1 ? "" : "s"} ready across ${timelineDays.value.length || 1} day(s)`;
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

    const availableSubjects = computed(() => {
      const set = new Set(errors.value.map((e) => e.question?.subject).filter(Boolean));
      return Array.from(set).sort();
    });

    const activeFlashErr = computed(() => {
      if (!scopedErrors.value.length) return null;
      return scopedErrors.value[flashIdx.value % scopedErrors.value.length];
    });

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

    function statusDisplay(st) {
      if (st === "Revised") return "Revising";
      if (!st || st === "Unresolved") return "To practice";
      return st;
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
      selectedCalDay.value = "";
      fromDate.value = "";
      toDate.value = "";
      dueTodayOnly.value = false;
      loadAll();
    }

    async function loadCalendar() {
      try {
        const res = await api.get(`/api/review/calendar?month=${encodeURIComponent(activeMonth.value)}`);
        calDaysMap.value = res.days || {};
      } catch (_) {
        calDaysMap.value = {};
      }
    }

    function shiftMonth(delta) {
      const [y, m] = String(activeMonth.value || "2026-01").split("-").map(Number);
      const d = new Date(Date.UTC(y, (m || 1) - 1 + delta, 1));
      activeMonth.value = `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, "0")}`;
      loadCalendar();
    }

    function pickCalendarDay(ymd) {
      if (selectedCalDay.value === ymd) {
        selectedCalDay.value = "";
        fromDate.value = "";
        toDate.value = "";
      } else {
        selectedCalDay.value = ymd;
        fromDate.value = ymd;
        toDate.value = ymd;
      }
      loadDays(true);
    }

    async function loadDays(reset = true) {
      if (!reset) loadingMoreDays.value = true;
      try {
        const params = new URLSearchParams({ section: "errors" });
        if (activeType.value && activeType.value !== "all") params.set("type", activeType.value);
        if (searchText.value.trim()) params.set("q", searchText.value.trim());
        if (fromDate.value) params.set("from", fromDate.value);
        if (toDate.value) params.set("to", toDate.value);
        if (!reset && nextCursor.value) params.set("cursor", nextCursor.value);
        const res = await api.get(`/api/review/days?${params.toString()}`);
        if (reset) {
          timelineDays.value = res.days || [];
          if (!_calAutoInit && timelineDays.value.length > 0) {
            _calAutoInit = true;
            const fm = String(timelineDays.value[0].date || "").slice(0, 7);
            if (fm && fm !== activeMonth.value) {
              activeMonth.value = fm;
              loadCalendar();
            }
          }
        } else {
          timelineDays.value = [...timelineDays.value, ...(res.days || [])];
        }
        hasMoreDays.value = Boolean(res.has_more);
        nextCursor.value = res.next_cursor || null;
      } catch (_) {
        if (reset) timelineDays.value = [];
      } finally {
        loadingMoreDays.value = false;
      }
    }

    function loadMoreDays() {
      if (!hasMoreDays.value || !nextCursor.value || loadingMoreDays.value) return;
      loadDays(false);
    }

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
      } catch (err) {
        if (!usedSwr) store.toast(err.message, "error");
        loading.value = false;
      }
    }

    async function loadAll() {
      loadCalendar();
      await Promise.all([loadDays(true), loadErrors()]);
    }

    function onSearchInput() {
      clearTimeout(_searchDebounce);
      _searchDebounce = setTimeout(() => {
        loadDays(true);
        loadErrors();
      }, 220);
    }

    function openAttemptMistakes(card) {
      if (!card || !card.attempt_id) return;
      router.push(`/errors/${card.attempt_id}`);
    }

    async function practiceDay(ymd) {
      try {
        const dayDetail = await api.get(`/api/review/day/${encodeURIComponent(ymd)}`);
        const seen = new Set();
        for (const t of dayDetail.takeaways || []) {
          for (const s of t.sources || [{ question_id: t.question_id }]) {
            if (s.question_id) seen.add(s.question_id);
          }
        }
        const qIds = Array.from(seen);
        if (!qIds.length) {
          store.toast("No mistakes or starred questions on this day.", "info");
          return;
        }
        const res = await api.post("/api/errors/retry", { question_ids: qIds });
        router.push(`/exam/${res.attempt_id}`);
      } catch (err) {
        store.toast(err.message || "Could not start day practice.", "error");
      }
    }

    async function removeSelectedExam(examId, examTitle) {
      if (!examId) return;
      try {
        await api.del(`/api/exams/${examId}`);
        if (store.user?.id && typeof localDb !== "undefined" && localDb.clearSwrCache) {
          await localDb.clearSwrCache(store.user.id);
        }
        store.toast(`Removed "${examTitle || "test"}" everywhere.`, "info", async () => {
          await api.post(`/api/exams/${examId}/restore`, {});
          if (store.user?.id && typeof localDb !== "undefined" && localDb.clearSwrCache) {
            await localDb.clearSwrCache(store.user.id);
          }
          await loadAll();
        });
        await loadAll();
      } catch (e) {
        store.toast(e.message, "error");
      }
    }

    function errKey(err) {
      if (!err) return "";
      return err.id ? String(err.id) : `q-${err.question_id}`;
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
        await loadAll();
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
            await api.post(`/api/questions/${q.id}/accept-alternative`, { blank_index: idx, answer: val });
          }
        }
        store.toast("Added to accepted alternatives & re-scored!", "success");
        await loadAll();
      } catch (e) {
        store.toast(e.message, "error");
      }
    }

    async function updateEntry(err) {
      try {
        if (err.id) {
          await api.patch(`/api/errors/${err.id}`, { reason_tag: err.reason_tag, status: err.status, note: err.note });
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

    onMounted(() => {
      try {
        if (!localStorage.getItem("ef_coach_errors_v1")) coachStep.value = 1;
      } catch (_) {}
      window.addEventListener("keydown", onFlashKey);
      loadAll();
    });

    onUnmounted(() => {
      window.removeEventListener("keydown", onFlashKey);
      clearTimeout(_searchDebounce);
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
      errSortOrder,
      timelineDays,
      displayDays,
      hasMoreDays,
      loadingMoreDays,
      selectedCalDay,
      calExpanded,
      activeMonth,
      monthLabel,
      calendarLeadingBlanks,
      calendarCells,
      isMistakeFilterActive,
      scopedErrors,
      visibleCount,
      visibleErrors,
      groupedVisibleErrors,
      statusCounts,
      headerSubtitle,
      activeSheetFilterCount,
      overflowMenuItems,
      errListRef,
      reasonTags,
      availableSubjects,
      unresolvedCount,
      subjectColor,
      subjectDotStyle,
      isGroupOpen,
      toggleGroup,
      isExpanded,
      toggleExpand,
      statusDisplay,
      setStatusChip,
      clearAllFilters,
      shiftMonth,
      pickCalendarDay,
      loadMoreDays,
      loadErrors,
      onSearchInput,
      openAttemptMistakes,
      practiceDay,
      removeSelectedExam,
      updateEntry,
      startRetryQuiz,
      exportPrintPdf,
      formatAcceptedErr,
      overrideErrorGrade,
      acceptErrorAlternative,
      errorGroup,
      errKey,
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
