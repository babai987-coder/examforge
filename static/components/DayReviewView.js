/* Day Summary, Grouped Takeaways, Day Exams & Shared Day Notes View (#/day/:date) */

const DayReviewView = {
  template: `
    <div id="dayReviewRoot" class="pb-5">
      <nav aria-label="Breadcrumb" class="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-3 no-print">
        <ol class="breadcrumb mb-0 small">
          <li class="breadcrumb-item">
            <router-link to="/solutions" class="text-decoration-none">Answers &amp; Solutions</router-link>
          </li>
          <li class="breadcrumb-item">
            <router-link to="/errors" class="text-decoration-none">Error Analysis</router-link>
          </li>
          <li class="breadcrumb-item active" aria-current="page">{{ dateStr }}</li>
        </ol>
        <div class="d-flex align-items-center gap-2">
          <button
            type="button"
            class="btn btn-outline-secondary btn-sm ef-touch-target"
            aria-label="Prev day"
            @click="goDay(dayData?.prev_date || offsetDay(-1))"
          >
            <i class="bi bi-chevron-left" aria-hidden="true"></i> Prev
          </button>
          <button
            type="button"
            class="btn btn-outline-secondary btn-sm ef-touch-target"
            aria-label="Next day"
            @click="goDay(dayData?.next_date || offsetDay(1))"
          >
            Next <i class="bi bi-chevron-right" aria-hidden="true"></i>
          </button>
        </div>
      </nav>

      <div v-if="loading && !dayData" class="ef-card mb-4">
        <ef-skeleton height="28px" width="42%" class="mb-2" />
        <ef-skeleton height="18px" width="72%" class="mb-3" />
        <ef-skeleton height="140px" />
      </div>

      <div v-else-if="loadError" class="ef-card">
        <ef-empty-state
          kind="exams"
          title="Could not load day summary"
          :description="loadError"
          primary-label="Back to Error Analysis"
          @primary="$router.push('/errors')"
        />
      </div>

      <template v-else-if="dayData">
        <!-- Day Header Card -->
        <div class="ef-card mb-4 no-print">
          <div class="d-flex flex-wrap justify-content-between align-items-start gap-3">
            <div>
              <h1 class="h3 mb-2">{{ dayData.heading }}</h1>
              <div class="d-flex flex-wrap gap-2 small">
                <span class="ef-chip ef-tone-neutral ef-tabular">{{ dayData.stats?.attempt_count || 0 }} Test{{ (dayData.stats?.attempt_count || 0) === 1 ? '' : 's' }}</span>
                <span class="ef-chip ef-tone-success ef-tabular">{{ dayData.stats?.correct || 0 }} Correct</span>
                <span class="ef-chip ef-tone-danger ef-tabular">{{ dayData.stats?.wrong || 0 }} Mistakes</span>
                <span class="ef-chip ef-tone-warning ef-tabular">{{ dayData.stats?.starred || 0 }} Starred</span>
                <span class="ef-chip ef-tone-accent ef-tabular">{{ dayData.stats?.takeaway_count || 0 }} Takeaways</span>
                <span class="ef-chip ef-tone-neutral ef-tabular">Skipped: {{ dayData.skipped_count || 0 }}</span>
              </div>
            </div>
            <div class="d-flex flex-wrap gap-2">
              <button
                type="button"
                class="btn btn-ef-primary btn-sm ef-touch-target"
                :disabled="retryQuestionIds.length === 0"
                @click="practiceDayMistakes"
              >
                <i class="bi bi-arrow-repeat me-1" aria-hidden="true"></i>Practice day mistakes ({{ retryQuestionIds.length }})
              </button>
            </div>
          </div>

          <div class="ef-segmented mt-3" role="tablist" aria-label="Day review sections">
            <button
              v-for="tb in dayTabs"
              :key="tb.id"
              type="button"
              role="tab"
              class="ef-segmented-btn"
              :class="{ 'is-active': activeTab === tb.id }"
              :aria-selected="activeTab === tb.id ? 'true' : 'false'"
              :aria-label="tb.label"
              @click="switchTab(tb.id)"
            >{{ tb.label }}</button>
          </div>
        </div>

        <!-- TAB 1: SUMMARY (TAKEAWAYS) -->
        <section v-if="activeTab === 'summary'" aria-label="Daily rules and takeaways">
          <div class="ef-card mb-3">
            <div class="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-3">
              <div>
                <h2 class="h5 mb-1">Rules &amp; takeaways ({{ visibleTakeaways.length }})</h2>
                <p class="small text-muted mb-0">Skipped questions are not included.</p>
              </div>
              <div class="d-flex flex-wrap gap-2">
                <button type="button" class="btn btn-outline-secondary btn-sm" :disabled="!visibleTakeaways.length" @click="copyTakeawaysText">
                  <i class="bi bi-clipboard me-1" aria-hidden="true"></i>Copy as text
                </button>
                <button type="button" class="btn btn-outline-secondary btn-sm" :disabled="!visibleTakeaways.length" @click="copyTakeawaysMarkdown">
                  <i class="bi bi-markdown me-1" aria-hidden="true"></i>Copy as Markdown
                </button>
                <button type="button" class="btn btn-outline-secondary btn-sm" :disabled="!visibleTakeaways.length" @click="downloadDayPdf">
                  <i class="bi bi-printer me-1" aria-hidden="true"></i>Download PDF
                </button>
                <button type="button" class="btn btn-outline-primary btn-sm" :disabled="!visibleTakeaways.length" @click="sendToNotesPdf">
                  <i class="bi bi-file-earmark-pdf me-1" aria-hidden="true"></i>Send to Notes -&gt; PDF
                </button>
                <button type="button" id="dayListenBtn" class="btn btn-outline-secondary btn-sm" :disabled="!visibleTakeaways.length" @click="openInListen">
                  <i class="bi bi-headphones me-1" aria-hidden="true"></i>Listen
                </button>
                <button type="button" class="btn btn-ef-primary btn-sm" :disabled="!reviewableTakeaways.length" @click="startTwoMinReview">
                  <i class="bi bi-stopwatch me-1" aria-hidden="true"></i>Start 2-minute review
                </button>
                <button type="button" class="btn btn-outline-secondary btn-sm" title="Refresh automatic takeaways (keeps your edits)" @click="regenerateTakeaways">
                  <i class="bi bi-arrow-clockwise me-1" aria-hidden="true"></i>Regenerate
                </button>
              </div>
            </div>

            <div class="d-flex flex-wrap gap-2" role="group" aria-label="Filter takeaways by source">
              <button type="button" class="btn btn-sm" :class="sourceFilter === 'all' ? 'btn-ef-primary' : 'btn-outline-secondary'" @click="sourceFilter = 'all'">
                All ({{ dayData.takeaways.length }})
              </button>
              <button type="button" class="btn btn-sm" :class="sourceFilter === 'errors' ? 'btn-ef-primary' : 'btn-outline-secondary'" @click="sourceFilter = 'errors'">
                From your mistakes ({{ fromMistakesCount }})
              </button>
              <button type="button" class="btn btn-sm" :class="sourceFilter === 'starred' ? 'btn-ef-primary' : 'btn-outline-secondary'" @click="sourceFilter = 'starred'">
                From starred questions ({{ fromStarredCount }})
              </button>
            </div>
          </div>

          <div v-if="groupedVisibleTakeaways.length === 0" class="ef-card mb-3">
            <ef-empty-state
              kind="errors"
              title="No takeaways on this day yet"
              description="Mistakes you answered wrongly and questions you starred on this day appear here automatically."
            />
          </div>

          <div v-else ref="takeawayListRef" class="d-flex flex-column gap-3 mb-4">
            <div v-for="subjGroup in groupedVisibleTakeaways" :key="subjGroup.subject" class="ef-section-card">
              <h3 class="h5 mb-3 d-flex align-items-center gap-2">
                <i class="bi bi-bookmark-star text-primary" aria-hidden="true"></i>
                <span>{{ subjGroup.subject }}</span>
              </h3>
              <div v-for="topicGroup in subjGroup.topics" :key="topicGroup.topic" class="mb-3">
                <div class="small fw-semibold text-muted mb-2">{{ topicGroup.topic }}</div>
                <div class="d-flex flex-column gap-2">
                  <article
                    v-for="item in topicGroup.items"
                    :key="item.question_id"
                    class="ef-mistake-row p-3"
                    :data-qid="item.question_id"
                  >
                    <div class="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-2">
                      <div class="d-flex flex-wrap align-items-center gap-1">
                        <span v-if="item.is_error" class="ef-chip ef-tone-danger">From mistake</span>
                        <span v-if="item.is_starred" class="ef-chip ef-tone-warning"><i class="bi bi-star-fill me-1" aria-hidden="true"></i>Starred</span>
                        <span v-if="item.occurrences > 1" class="ef-chip ef-tone-accent ef-tabular">&times;{{ item.occurrences }} questions</span>
                        <span v-if="item.pinned" class="ef-chip ef-tone-info"><i class="bi bi-pin-angle-fill me-1" aria-hidden="true"></i>Pinned</span>
                        <span v-if="item.got_it_count > 0" class="ef-chip ef-tone-success ef-tabular">Reviewed ({{ item.got_it_count }})</span>
                      </div>
                      <div class="d-flex flex-wrap align-items-center gap-1 no-print">
                        <button
                          type="button"
                          class="btn btn-outline-secondary btn-sm"
                          title="Edit takeaway"
                          :aria-label="'Edit takeaway for Q' + item.number"
                          @click="startEditTakeaway(item)"
                        >
                          <i class="bi bi-pencil" aria-hidden="true"></i>
                        </button>
                        <button
                          type="button"
                          class="btn btn-sm"
                          :class="item.pinned ? 'btn-ef-primary' : 'btn-outline-secondary'"
                          :title="item.pinned ? 'Unpin takeaway' : 'Pin takeaway'"
                          :aria-label="(item.pinned ? 'Unpin' : 'Pin') + ' takeaway for Q' + item.number"
                          @click="togglePin(item)"
                        >
                          <i class="bi bi-pin-angle" aria-hidden="true"></i>
                        </button>
                        <button
                          type="button"
                          class="btn btn-outline-secondary btn-sm"
                          @click="setExcluded(item, true)"
                        >Not useful</button>
                        <button
                          type="button"
                          class="btn btn-outline-success btn-sm"
                          @click="markGotIt(item)"
                        >
                          <i class="bi bi-check2 me-1" aria-hidden="true"></i>Got it
                        </button>
                      </div>
                    </div>

                    <!-- Inline Editor or Rendered Takeaway -->
                    <div v-if="editingQid === item.question_id" class="mb-2">
                      <label :for="'tk-edit-' + item.question_id" class="visually-hidden">Edit takeaway rule</label>
                      <div class="input-group input-group-sm">
                        <input
                          :id="'tk-edit-' + item.question_id"
                          type="text"
                          maxlength="300"
                          class="form-control"
                          v-model="editDraftText"
                          placeholder="One short rule or formula (max 300 chars)..."
                          @keydown.enter.prevent="saveEditTakeaway(item)"
                        />
                        <button type="button" class="btn btn-ef-primary" @click="saveEditTakeaway(item)">Save</button>
                        <button type="button" class="btn btn-outline-secondary" @click="editingQid = null">Cancel</button>
                      </div>
                    </div>
                    <div v-else-if="item.text && item.text.trim()" class="mb-2 fw-medium">
                      <ef-rich
                        :content="item.text"
                        content-format="md"
                        :question-id="'tk-' + item.question_id"
                        scope="takeaway"
                      />
                    </div>
                    <div v-else class="mb-2">
                      <button type="button" class="btn btn-outline-primary btn-sm" @click="startEditTakeaway(item)">
                        <i class="bi bi-plus-circle me-1" aria-hidden="true"></i>Add a takeaway
                      </button>
                    </div>

                    <!-- Source Reference Chips -->
                    <div class="d-flex flex-wrap gap-1 small">
                      <router-link
                        v-for="src in (item.sources || [defaultSourceRef(item)])"
                        :key="'src-' + src.question_id"
                        :to="sourceLink(src)"
                        class="ef-chip ef-tone-neutral text-decoration-none"
                      >
                        Q{{ src.number }}, {{ src.exam_title }}
                      </router-link>
                    </div>
                  </article>
                </div>
              </div>
            </div>
          </div>

          <details v-if="(dayData.excluded_takeaways || []).length > 0" class="ef-card mb-3">
            <summary class="small fw-semibold text-muted" style="cursor: pointer;">
              Excluded ({{ dayData.excluded_takeaways.length }})
            </summary>
            <div class="d-flex flex-column gap-2 mt-3">
              <div v-for="exItem in dayData.excluded_takeaways" :key="'ex-' + exItem.question_id" class="d-flex justify-content-between align-items-center gap-2 border rounded p-2 small">
                <span class="text-muted">{{ exItem.text || ('Q' + exItem.number + ' (no text)') }}</span>
                <button type="button" class="btn btn-outline-secondary btn-sm" @click="setExcluded(exItem, false)">Restore</button>
              </div>
            </div>
          </details>
        </section>

        <!-- TAB 2: EXAMS -->
        <section v-else-if="activeTab === 'exams'" aria-label="Exams on this day">
          <div v-if="!(dayData.exam_cards || []).length" class="ef-card">
            <ef-empty-state
              kind="exams"
              title="No exams recorded on this day"
              description="Any tests you take on this date appear here."
              primary-label="Take a Test"
              @primary="$router.push('/take-test')"
            />
          </div>
          <div v-else class="ef-err-test-grid">
            <article v-for="card in dayData.exam_cards" :key="'day-card-' + card.attempt_id" class="ef-err-test-card">
              <div class="ef-err-test-card-head">
                <div class="d-flex flex-wrap align-items-center gap-1">
                  <span v-if="card.time" class="ef-err-date-pill"><i class="bi bi-clock me-1" aria-hidden="true"></i>{{ card.time }}</span>
                  <span class="ef-chip ef-tone-neutral">{{ card.duration_min ? card.duration_min + 'm' : card.type }}</span>
                  <span v-if="card.is_retry" class="ef-chip ef-tone-info">Retry</span>
                </div>
              </div>
              <div class="p-3">
                <div class="ef-err-test-card-title">{{ card.title }}</div>
                <div class="d-flex align-items-center gap-3 mb-2">
                  <ef-progress-ring :percent="card.percent ?? 0" :size="44" :stroke="5" :label="card.percent != null ? (Math.round(card.percent) + '%') : '—'" />
                  <div class="small text-muted ef-tabular">
                    {{ card.has_key ? (card.score + ' / ' + card.max_score) : 'Unscored' }}
                  </div>
                </div>
                <div class="d-flex flex-wrap gap-1 mb-3">
                  <span class="ef-chip ef-tone-success">{{ card.correct }} Correct</span>
                  <span class="ef-chip ef-tone-danger">{{ card.wrong }} Wrong</span>
                  <span class="ef-chip ef-tone-neutral">{{ card.skipped }} Skipped</span>
                </div>
                <div class="d-flex gap-2">
                  <router-link :to="'/solutions/' + card.attempt_id" class="btn btn-ef-primary btn-sm flex-grow-1 text-center">Open solutions</router-link>
                  <router-link :to="'/errors/' + card.attempt_id" class="btn btn-outline-secondary btn-sm flex-grow-1 text-center">Open mistakes</router-link>
                </div>
              </div>
            </article>
          </div>
        </section>

        <!-- TAB 3: NOTES -->
        <section v-else-if="activeTab === 'notes'" aria-label="Day notes and Arena journal">
          <div class="ef-card mb-4">
            <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
              <div>
                <h2 class="h5 mb-0">Day Note ({{ dateStr }})</h2>
                <small class="text-muted">Synced directly with your My Arena daily notes (owner-only).</small>
              </div>
              <div class="d-flex align-items-center gap-2">
                <span v-if="noteStatus === 'saving'" class="small text-muted">Saving...</span>
                <span v-else-if="noteStatus === 'saved'" class="small text-success-emphasis"><i class="bi bi-check2 me-1" aria-hidden="true"></i>Saved</span>
                <span v-else-if="noteStatus === 'conflict'" class="small text-danger-emphasis">Updated elsewhere — reload</span>
                <button type="button" class="btn btn-outline-secondary btn-sm" @click="notePreviewMode = !notePreviewMode">
                  {{ notePreviewMode ? 'Edit' : 'Preview' }}
                </button>
              </div>
            </div>

            <div v-if="noteConflict" class="alert alert-warning small py-2 mb-3 d-flex justify-content-between align-items-center gap-2">
              <span>This note was edited in another tab. Load latest or overwrite?</span>
              <div class="d-flex gap-2">
                <button type="button" class="btn btn-outline-secondary btn-sm" @click="acceptRemoteNote">Load Latest</button>
                <button type="button" class="btn btn-ef-primary btn-sm" @click="forceSaveNote">Overwrite</button>
              </div>
            </div>

            <!-- Markdown Toolbar -->
            <div v-if="!notePreviewMode" class="d-flex flex-wrap gap-1 mb-2">
              <button type="button" class="btn btn-outline-secondary btn-sm" title="Bold" aria-label="Bold" @click="insertNoteMd('**bold**')"><i class="bi bi-type-bold" aria-hidden="true"></i></button>
              <button type="button" class="btn btn-outline-secondary btn-sm" title="Italic" aria-label="Italic" @click="insertNoteMd('*italic*')"><i class="bi bi-type-italic" aria-hidden="true"></i></button>
              <button type="button" class="btn btn-outline-secondary btn-sm" title="Bullet list" aria-label="Bullet list" @click="insertNoteList"><i class="bi bi-list-ul" aria-hidden="true"></i></button>
              <button type="button" class="btn btn-outline-secondary btn-sm" title="Inline math" aria-label="Inline math" @click="insertNoteMd('$x^2$')"><i class="bi bi-superscript" aria-hidden="true"></i></button>
              <button type="button" class="btn btn-outline-secondary btn-sm" title="Code block" aria-label="Code block" @click="insertNoteCode">Code</button>
              <button type="button" class="btn btn-outline-secondary btn-sm" title="Quote" aria-label="Quote" @click="insertNoteQuote">Quote</button>
            </div>

            <div v-if="!notePreviewMode">
              <label for="dayNoteEditor" class="visually-hidden">Day note Markdown</label>
              <textarea
                ref="noteTextareaRef"
                id="dayNoteEditor"
                rows="8"
                maxlength="20000"
                class="form-control font-monospace"
                placeholder="Write today's study reflections, key formulas, or mistakes to revisit..."
                v-model="noteBody"
                @input="scheduleNoteSave"
              ></textarea>
              <div class="d-flex justify-content-between align-items-center mt-2 small text-muted">
                <span>{{ (noteBody || '').length }} / 20,000 characters</span>
                <button type="button" class="btn btn-outline-primary btn-sm" @click="saveDayNoteNow">Save note</button>
              </div>
            </div>
            <div v-else class="p-3 rounded border bg-body-tertiary">
              <ef-rich :content="noteBody || '_Nothing written yet._'" content-format="md" :question-id="'day-note-prev-' + dateStr" scope="note" />
            </div>
          </div>

          <!-- Read-only Arena Journal Entries for this date -->
          <div class="ef-card">
            <div class="d-flex justify-content-between align-items-center gap-2 mb-3">
              <h3 class="h6 mb-0">My Arena Journal Entries ({{ arenaJournalNotes.length }})</h3>
              <router-link to="/arena" class="btn btn-outline-secondary btn-sm">Open in My Arena</router-link>
            </div>
            <div v-if="arenaJournalNotes.length === 0" class="small text-muted">
              No Arena quick notes logged for this date yet.
            </div>
            <div v-else class="d-flex flex-column gap-3">
              <div v-for="an in arenaJournalNotes" :key="'an-' + an.id" class="p-3 rounded border bg-body-tertiary small">
                <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-1">
                  <strong>{{ an.title || 'Daily Quick Note' }}</strong>
                  <div class="d-flex gap-1">
                    <span v-if="an.mood" class="ef-chip ef-tone-neutral">Mood {{ an.mood }}/5</span>
                    <span v-if="an.energy" class="ef-chip ef-tone-neutral">Energy {{ an.energy }}/5</span>
                    <span v-for="tg in (an.tags || [])" :key="tg" class="ef-chip ef-tone-accent">#{{ tg }}</span>
                  </div>
                </div>
                <ef-rich :content="an.content_md || ''" content-format="md" :question-id="'day-arena-note-' + an.id" scope="note" />
              </div>
            </div>
          </div>
        </section>
      </template>

      <!-- 2-MINUTE FLASHCARD REVIEW MODAL -->
      <div
        v-if="reviewModalOpen && activeReviewCard"
        class="modal d-block no-print"
        style="background: rgba(15, 23, 42, 0.72); z-index: 1080;"
        role="dialog"
        aria-modal="true"
        aria-label="2-Minute Takeaway Review"
      >
        <div class="modal-dialog modal-dialog-centered">
          <div class="modal-content">
            <div class="modal-header">
              <div>
                <h2 class="modal-title h5 fw-bold mb-0">2-Minute Review ({{ reviewIdx + 1 }} / {{ reviewableTakeaways.length }})</h2>
                <div class="small text-muted ef-tabular">{{ reviewTimerLabel }} remaining</div>
              </div>
              <button type="button" class="btn-close" aria-label="Close 2-minute review" @click="closeTwoMinReview"></button>
            </div>
            <div class="modal-body">
              <div class="d-flex flex-wrap gap-1 mb-2 small">
                <span class="ef-chip ef-tone-accent">{{ activeReviewCard.subject }} &middot; {{ activeReviewCard.topic }}</span>
              </div>
              <div class="p-3 rounded border bg-body-tertiary">
                <ef-rich :content="activeReviewCard.text" content-format="md" :question-id="'rev-card-' + activeReviewCard.question_id" scope="takeaway" />
              </div>
            </div>
            <div class="modal-footer justify-content-between">
              <div class="d-flex gap-2">
                <button type="button" class="btn btn-outline-secondary btn-sm" :disabled="reviewIdx === 0" @click="reviewIdx--">Prev</button>
                <button type="button" class="btn btn-outline-secondary btn-sm" :disabled="reviewIdx >= reviewableTakeaways.length - 1" @click="reviewIdx++">Next</button>
              </div>
              <button type="button" class="btn btn-ef-primary btn-sm" @click="gotItAndNext(activeReviewCard)">Got it</button>
            </div>
          </div>
        </div>
      </div>
    </div>
  `,

  setup() {
    const { ref, computed, onMounted, onUnmounted, watch, nextTick } = Vue;
    const route = VueRouter.useRoute();
    const router = VueRouter.useRouter();

    const loading = ref(true);
    const loadError = ref("");
    const dayData = ref(null);
    const activeTab = ref("summary");
    const sourceFilter = ref("all");
    const takeawayListRef = ref(null);

    const editingQid = ref(null);
    const editDraftText = ref("");

    const noteBody = ref("");
    const noteRev = ref(0);
    const noteStatus = ref("");
    const noteConflict = ref(null);
    const notePreviewMode = ref(false);
    const noteTextareaRef = ref(null);
    let _noteTimer = null;

    const reviewModalOpen = ref(false);
    const reviewIdx = ref(0);
    const reviewSecLeft = ref(120);
    let _revInterval = null;

    const dateStr = computed(() => String(route.params.date || ""));

    const dayTabs = computed(() => [
      { id: "summary", label: "Summary" },
      { id: "exams", label: `Exams (${dayData.value?.exam_cards?.length || 0})` },
      { id: "notes", label: "Notes" },
    ]);

    const fromMistakesCount = computed(() => (dayData.value?.takeaways || []).filter((t) => t.is_error).length);
    const fromStarredCount = computed(() => (dayData.value?.takeaways || []).filter((t) => t.is_starred).length);

    const visibleTakeaways = computed(() => {
      const list = dayData.value?.takeaways || [];
      if (sourceFilter.value === "errors") return list.filter((t) => t.is_error);
      if (sourceFilter.value === "starred") return list.filter((t) => t.is_starred);
      return list;
    });

    const groupedVisibleTakeaways = computed(() => {
      const map = new Map();
      for (const item of visibleTakeaways.value) {
        const s = item.subject || "General";
        const tp = item.topic || "General";
        if (!map.has(s)) map.set(s, new Map());
        const tmap = map.get(s);
        if (!tmap.has(tp)) tmap.set(tp, []);
        tmap.get(tp).push(item);
      }
      const out = [];
      for (const s of Array.from(map.keys()).sort()) {
        const tmap = map.get(s);
        const topics = Array.from(tmap.keys()).sort().map((tp) => ({ topic: tp, items: tmap.get(tp) }));
        out.push({ subject: s, topics });
      }
      return out;
    });

    const reviewableTakeaways = computed(() => visibleTakeaways.value.filter((t) => (t.text || "").trim().length > 0));
    const activeReviewCard = computed(() => reviewableTakeaways.value[reviewIdx.value] || null);
    const reviewTimerLabel = computed(() => {
      const m = Math.floor(reviewSecLeft.value / 60);
      const s = reviewSecLeft.value % 60;
      return `${m}:${String(s).padStart(2, "0")}`;
    });

    const retryQuestionIds = computed(() => {
      const seen = new Set();
      for (const t of dayData.value?.takeaways || []) {
        for (const src of t.sources || [{ question_id: t.question_id }]) {
          if (src.question_id) seen.add(src.question_id);
        }
      }
      return Array.from(seen);
    });

    const arenaJournalNotes = computed(() => {
      const rows = dayData.value?.arena_notes || [];
      return rows;
    });

    function offsetDay(delta) {
      const [y, m, d] = dateStr.value.split("-").map(Number);
      if (!y || !m || !d) return dateStr.value;
      const dt = new Date(Date.UTC(y, m - 1, d + delta));
      return dt.toISOString().slice(0, 10);
    }

    function goDay(targetDate) {
      if (!targetDate) return;
      router.push({ path: `/day/${targetDate}`, query: activeTab.value !== "summary" ? { tab: activeTab.value } : {} });
    }

    function switchTab(id) {
      activeTab.value = id;
    }

    function defaultSourceRef(item) {
      return {
        question_id: item.question_id,
        number: item.number,
        attempt_id: item.attempt_id,
        exam_id: item.exam_id,
        exam_title: item.exam_title || "Exam",
      };
    }

    function sourceLink(src) {
      if (src?.attempt_id) {
        return { path: `/solutions/${src.attempt_id}`, query: { q: src.question_id } };
      }
      return "/solutions";
    }

    async function loadDay() {
      if (!dateStr.value) return;
      loading.value = true;
      loadError.value = "";
      try {
        const res = await api.get(`/api/review/day/${encodeURIComponent(dateStr.value)}`);
        dayData.value = res;
        noteBody.value = res.day_note?.body_md || "";
        noteRev.value = Number(res.day_note?.rev || 0);
        noteStatus.value = noteBody.value ? "saved" : "";
        noteConflict.value = null;
        await nextTick();
      } catch (err) {
        loadError.value = err?.message || "Failed to load day review.";
      } finally {
        loading.value = false;
      }
    }

    function startEditTakeaway(item) {
      editingQid.value = item.question_id;
      editDraftText.value = item.text || "";
    }

    async function saveEditTakeaway(item) {
      try {
        await api.put(`/api/review/takeaways/${item.question_id}`, { text: editDraftText.value.trim() });
        editingQid.value = null;
        store.toast("Takeaway updated.", "success");
        await loadDay();
      } catch (err) {
        store.toast(err.message || "Could not update takeaway.", "error");
      }
    }

    async function togglePin(item) {
      try {
        await api.put(`/api/review/takeaways/${item.question_id}`, { pinned: !item.pinned });
        await loadDay();
      } catch (err) {
        store.toast(err.message || "Failed to update pin.", "error");
      }
    }

    async function setExcluded(item, excluded) {
      try {
        await api.put(`/api/review/takeaways/${item.question_id}`, { excluded });
        store.toast(excluded ? "Hidden from summary." : "Restored to summary.", "info");
        await loadDay();
      } catch (err) {
        store.toast(err.message || "Failed to update takeaway.", "error");
      }
    }

    async function markGotIt(item) {
      try {
        await api.post(`/api/review/takeaways/${item.question_id}/reviewed`, { rating: "got_it" });
        store.toast("Marked reviewed!", "success");
        await loadDay();
      } catch (err) {
        store.toast(err.message || "Could not save review.", "error");
      }
    }

    async function regenerateTakeaways() {
      try {
        const res = await api.post(`/api/review/day/${encodeURIComponent(dateStr.value)}/takeaways/regenerate`, {});
        store.toast(`Regenerated ${res.updated || 0} auto takeaway(s) (kept ${res.skipped_user_edits || 0} custom edit(s)).`, "success");
        await loadDay();
      } catch (err) {
        store.toast(err.message || "Regenerate failed.", "error");
      }
    }

    async function practiceDayMistakes() {
      if (!retryQuestionIds.value.length) return;
      try {
        const res = await api.post("/api/errors/retry", { question_ids: retryQuestionIds.value });
        router.push(`/exam/${res.attempt_id}`);
      } catch (err) {
        store.toast(err.message || "Could not start Retry Mode.", "error");
      }
    }

    function composeTakeawaysText() {
      const lines = [`${dayData.value?.heading || dateStr.value} — Takeaways`, ""];
      for (const sg of groupedVisibleTakeaways.value) {
        lines.push(`${sg.subject}:`);
        for (const tg of sg.topics) {
          for (const it of tg.items) {
            if (!(it.text || "").trim()) continue;
            const srcNames = (it.sources || []).map((s) => `Q${s.number} ${s.exam_title}`).join("; ");
            lines.push(`- [${tg.topic}] ${it.text} (${srcNames})`);
          }
        }
        lines.push("");
      }
      return lines.join("\n").trim() + "\n";
    }

    function composeTakeawaysMarkdown(asCallouts = false) {
      const lines = [`# Rules & Takeaways — ${dayData.value?.heading || dateStr.value}`, ""];
      for (const sg of groupedVisibleTakeaways.value) {
        lines.push(`## ${sg.subject}`, "");
        for (const tg of sg.topics) {
          lines.push(`### ${tg.topic}`, "");
          for (const it of tg.items) {
            if (!(it.text || "").trim()) continue;
            const srcNames = (it.sources || []).map((s) => `Q${s.number}, ${s.exam_title}`).join("; ");
            if (asCallouts) {
              const kind = it.text.includes("$") || it.text.includes("=") ? "FORMULA" : "NOTE";
              lines.push(`> [!${kind}] ${srcNames}`, `> ${it.text}`, "");
            } else {
              lines.push(`- ${it.text} _(${srcNames})_`);
            }
          }
          lines.push("");
        }
      }
      return lines.join("\n").trim() + "\n";
    }

    async function copyToClipboard(txt, label) {
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(txt);
        } else {
          const ta = document.createElement("textarea");
          ta.value = txt;
          document.body.appendChild(ta);
          ta.select();
          document.execCommand("copy");
          document.body.removeChild(ta);
        }
        store.toast(`${label} copied!`, "success");
      } catch (_) {
        store.toast("Copy unavailable in this browser context.", "warning");
      }
    }

    function copyTakeawaysText() {
      copyToClipboard(composeTakeawaysText(), "Takeaways text");
    }

    function copyTakeawaysMarkdown() {
      copyToClipboard(composeTakeawaysMarkdown(false), "Takeaways Markdown");
    }

    async function downloadDayPdf() {
      try {
        await Promise.all([
          EfVendor.ensureScript("/static/js/notes_pipeline.js"),
          EfVendor.ensureMarkdown(),
          EfVendor.ensureKatex(),
        ]);
        const NP = window.NotesPipeline || window.EfNotesPipeline;
        if (!NP) throw new Error("Print pipeline unavailable.");
        const md = composeTakeawaysMarkdown(true);
        const rendered = NP.renderMarkdownToCleanHtml(md, {
          marked: window.marked,
          DOMPurify: window.DOMPurify,
          katex: window.katex,
        });
        const docHtml = NP.buildPrintHtmlDocument({
          title: `Takeaways-${dateStr.value}`,
          dateLabel: dayData.value?.heading || dateStr.value,
          palette: "navy",
          density: "medium",
          contentHtml: rendered.html,
          origin: window.location.origin,
          includeInteractiveToolbar: false,
        });
        window.__efLastDayPrintHtml = docHtml;
        const iframe = document.createElement("iframe");
        iframe.setAttribute("title", "Day Takeaways Print Frame");
        iframe.style.position = "fixed";
        iframe.style.width = "0";
        iframe.style.height = "0";
        iframe.style.border = "0";
        document.body.appendChild(iframe);
        const doc = iframe.contentDocument;
        doc.open();
        doc.write(docHtml);
        doc.close();
        setTimeout(() => {
          try {
            iframe.contentWindow.focus();
            iframe.contentWindow.print();
          } catch (_) {}
          setTimeout(() => {
            try { iframe.remove(); } catch (_) {}
          }, 1000);
        }, 120);
      } catch (err) {
        store.toast(err.message || "PDF export unavailable.", "error");
      }
    }

    async function sendToNotesPdf() {
      const uid = store.user?.id;
      if (!uid || typeof localDb === "undefined" || !localDb.saveNotesDraft) {
        store.toast("Draft storage unavailable.", "warning");
        return;
      }
      const draftId = `day_takeaways_${dateStr.value}_${Date.now()}`;
      try {
        await localDb.saveNotesDraft(uid, {
          draftId,
          name: `Takeaways ${dateStr.value}`,
          content: composeTakeawaysMarkdown(true),
          createdAt: Date.now(),
          updatedAt: Date.now(),
        });
        await localDb.setNotesPref(uid, "lastDraftId", draftId);
        router.push("/notes-pdf");
      } catch (err) {
        store.toast(err.message || "Could not open Notes -> PDF.", "error");
      }
    }

    async function openInListen() {
      const uid = store.user?.id;
      const content = composeTakeawaysMarkdown(false);
      if (typeof sessionStorage !== "undefined") {
        sessionStorage.setItem("ef_listen_handoff", content);
      }
      if (uid && typeof localDb !== "undefined" && localDb.setPref) {
        await localDb.setPref(uid, "listen_handoff", { content, at: Date.now() }).catch(() => {});
      }
      router.push({ path: "/listen", query: { from: "day", date: dateStr.value } });
    }

    function startTwoMinReview() {
      if (!reviewableTakeaways.value.length) return;
      reviewIdx.value = 0;
      reviewSecLeft.value = 120;
      reviewModalOpen.value = true;
      clearInterval(_revInterval);
      _revInterval = setInterval(() => {
        if (reviewSecLeft.value > 0) reviewSecLeft.value -= 1;
        else clearInterval(_revInterval);
      }, 1000);
    }

    function closeTwoMinReview() {
      clearInterval(_revInterval);
      reviewModalOpen.value = false;
    }

    async function gotItAndNext(card) {
      await markGotIt(card);
      if (reviewIdx.value < reviewableTakeaways.value.length - 1) {
        reviewIdx.value += 1;
      } else {
        closeTwoMinReview();
      }
    }

    function insertNoteCode() {
      insertNoteMd("\n```python\n\n```\n");
    }

    function insertNoteList() {
      insertNoteMd("\n- ");
    }

    function insertNoteQuote() {
      insertNoteMd("\n> ");
    }

    function insertNoteMd(snippet) {
      const el = noteTextareaRef.value;
      const cur = noteBody.value || "";
      if (!el) {
        noteBody.value = cur + snippet;
        scheduleNoteSave();
        return;
      }
      const st = el.selectionStart || 0;
      const en = el.selectionEnd || 0;
      noteBody.value = cur.slice(0, st) + snippet + cur.slice(en);
      scheduleNoteSave();
      nextTick(() => {
        el.focus();
        el.setSelectionRange(st + snippet.length, st + snippet.length);
      });
    }

    function scheduleNoteSave() {
      noteStatus.value = "unsaved";
      clearTimeout(_noteTimer);
      _noteTimer = setTimeout(saveDayNoteNow, 500);
    }

    async function saveDayNoteNow(forceRev = null) {
      clearTimeout(_noteTimer);
      noteStatus.value = "saving";
      try {
        const res = await api.put(`/api/review/day/${encodeURIComponent(dateStr.value)}/note`, {
          body_md: noteBody.value,
          rev: forceRev !== null ? forceRev : noteRev.value,
        });
        noteRev.value = Number(res.rev || 1);
        noteStatus.value = "saved";
        noteConflict.value = null;
      } catch (err) {
        if (err && err.status === 409 && err.payload?.current_note) {
          noteConflict.value = err.payload.current_note;
          noteStatus.value = "conflict";
        } else {
          noteStatus.value = "";
          store.toast(err.message || "Failed to save note.", "error");
        }
      }
    }

    function acceptRemoteNote() {
      if (!noteConflict.value) return;
      noteBody.value = noteConflict.value.body_md || "";
      noteRev.value = Number(noteConflict.value.rev || 0);
      noteConflict.value = null;
      noteStatus.value = "saved";
    }

    function forceSaveNote() {
      const serverRev = Number(noteConflict.value?.rev ?? noteRev.value);
      saveDayNoteNow(serverRev);
    }

    watch(() => route.query.tab, (val) => {
      if (val && ["summary", "exams", "notes"].includes(String(val))) {
        activeTab.value = String(val);
      }
    }, { immediate: true });

    watch(() => route.params.date, () => loadDay());
    onMounted(() => loadDay());
    onUnmounted(() => {
      clearTimeout(_noteTimer);
      clearInterval(_revInterval);
    });

    return {
      loading,
      loadError,
      dayData,
      dateStr,
      activeTab,
      dayTabs,
      sourceFilter,
      fromMistakesCount,
      fromStarredCount,
      visibleTakeaways,
      groupedVisibleTakeaways,
      takeawayListRef,
      editingQid,
      editDraftText,
      retryQuestionIds,
      arenaJournalNotes,
      noteBody,
      noteStatus,
      noteConflict,
      notePreviewMode,
      noteTextareaRef,
      reviewModalOpen,
      reviewIdx,
      reviewableTakeaways,
      activeReviewCard,
      reviewTimerLabel,
      offsetDay,
      goDay,
      switchTab,
      defaultSourceRef,
      sourceLink,
      startEditTakeaway,
      saveEditTakeaway,
      togglePin,
      setExcluded,
      markGotIt,
      regenerateTakeaways,
      practiceDayMistakes,
      copyTakeawaysText,
      copyTakeawaysMarkdown,
      downloadDayPdf,
      sendToNotesPdf,
      openInListen,
      startTwoMinReview,
      closeTwoMinReview,
      gotItAndNext,
      insertNoteMd,
      insertNoteCode,
      insertNoteList,
      insertNoteQuote,
      scheduleNoteSave,
      saveDayNoteNow,
      acceptRemoteNote,
      forceSaveNote,
    };
  },
};
if (typeof window !== "undefined") window.DayReviewView = DayReviewView;
