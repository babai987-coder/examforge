/* My Arena — Manifest (Goals, Affirmations, Vision Board & Slideshow) + Notes (Daily Reflection Journal) */

const ArenaManifestTab = {
  props: {
    mode: { type: String, default: "all" },
    userId: { type: [Number, String], default: null },
    todayIso: { type: String, required: true },
    selectedDate: { type: String, required: true },
  },
  emits: ["affirmation-updated", "outbox-changed"],
  template: `
    <div id="arenaManifestTab">
      <!-- MANIFEST TAB -->
      <section v-if="mode === 'manifest' || mode === 'all'" aria-label="Manifestation suite" class="d-flex flex-column gap-3 mb-4">
        <!-- 1. GOALS & MILESTONES -->
        <ef-section-card title="Goals & Milestones" description="Set calm targets, break them into steps, or link them automatically to your test stats.">
          <template #header-actions>
            <ef-segmented :options="goalFilters" v-model="goalFilter" />
            <button type="button" id="arenaOpenAddGoalBtn" class="btn btn-ef-primary btn-sm ef-touch-target" @click="openGoalCreateSheet()">
              <i class="bi bi-plus-lg me-1" aria-hidden="true"></i>Add Goal
            </button>
          </template>

          <ef-empty-state
            v-if="filteredGoals.length === 0"
            kind="goals"
            title="Set your first study goal"
            description="Track targets manually or sync automatically with your ExamForge tests and study hours."
            primary-label="Add Goal"
            :examples="['Finish Algorithms Revision', 'Reach 80% Mock Accuracy']"
            @primary="openGoalCreateSheet()"
            @example="(ex) => openGoalCreateSheet(ex)"
          />

          <div v-else class="row g-3">
            <div v-for="g in filteredGoals" :key="g.id" class="col-12 col-md-6">
              <div
                class="border rounded-3 p-3 h-100 d-flex flex-column justify-content-between"
                style="background: var(--ef-bg-raised); border-color: var(--ef-border);"
              >
                <div class="d-flex align-items-start justify-content-between gap-2">
                  <button
                    type="button"
                    class="btn btn-link text-body text-start p-0 text-decoration-none flex-grow-1"
                    @click="openGoalDetail(g)"
                  >
                    <div class="fw-semibold">{{ g.title }}</div>
                    <div class="ef-text-secondary mt-1">{{ metricLabel(g.metric_type) }} &middot; {{ g.effective_value ?? g.current_value ?? 0 }}/{{ g.target_value }}</div>
                  </button>
                  <ef-progress-ring :percent="goalProgressPct(g)" :size="52" :stroke="5" :label="goalProgressPct(g) + '%'" />
                </div>

                <div class="d-flex flex-wrap align-items-center justify-content-between gap-2 mt-3 pt-2 border-top">
                  <div class="d-flex flex-wrap align-items-center gap-2 ef-text-secondary">
                    <span v-if="g.target_date" class="ef-filter-chip">{{ daysLeftLabel(g) }}</span>
                    <span>{{ doneMilestonesCount(g) }}/{{ (g.milestones || []).length }} steps</span>
                  </div>
                  <div class="d-flex align-items-center gap-1">
                    <button
                      v-if="g.metric_type === 'manual' && g.status === 'active'"
                      type="button"
                      class="btn btn-outline-primary btn-sm ef-touch-target"
                      @click="stepGoalValue(g, 1)"
                      :aria-label="'+1 increment ' + g.title"
                    >+1</button>
                    <button
                      type="button"
                      class="btn btn-outline-secondary btn-sm ef-touch-target"
                      @click="openGoalDetail(g)"
                      :aria-label="'Open details for ' + g.title"
                    >Details</button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </ef-section-card>

        <!-- 2. TODAY'S AFFIRMATION HERO -->
        <ef-section-card title="Today's Affirmation" description="Quiet daily reminders to keep your focus steady before studying.">
          <template #header-actions>
            <button type="button" id="arenaManageAffBtn" class="btn btn-outline-secondary btn-sm ef-touch-target" @click="affSheetOpen = true">
              <i class="bi bi-sliders me-1" aria-hidden="true"></i>Manage ({{ affirmations.length }})
            </button>
          </template>

          <div v-if="!displayedAffirmation" class="text-center py-3">
            <p class="ef-text-secondary mb-2">Write a short phrase you want to see before every focused study block.</p>
            <button type="button" class="btn btn-outline-primary btn-sm ef-touch-target" @click="affSheetOpen = true">Add Affirmation</button>
          </div>
          <div v-else class="p-3 rounded-3 border" style="background: var(--ef-accent-tint-08); border-color: var(--ef-border);">
            <div class="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-2">
              <span class="ef-chip ef-chip--accent text-uppercase">{{ displayedAffirmation.category || 'focus' }}</span>
              <span class="ef-text-secondary" v-if="activeAffirmations.length > 1">{{ (affIndex % activeAffirmations.length) + 1 }} of {{ activeAffirmations.length }}</span>
            </div>
            <blockquote class="ef-h2 mb-3" style="line-height: 1.4;">"{{ displayedAffirmation.text }}"</blockquote>
            <div class="d-flex flex-wrap align-items-center justify-content-between gap-2">
              <div class="d-flex gap-2">
                <button
                  v-if="activeAffirmations.length > 1"
                  type="button"
                  class="btn btn-outline-secondary btn-sm ef-touch-target"
                  @click="prevAffirmation"
                  aria-label="Previous affirmation"
                ><i class="bi bi-chevron-left" aria-hidden="true"></i> Prev</button>
                <button
                  v-if="activeAffirmations.length > 1"
                  type="button"
                  class="btn btn-outline-secondary btn-sm ef-touch-target"
                  @click="nextAffirmation"
                  aria-label="Next affirmation"
                >Next <i class="bi bi-chevron-right" aria-hidden="true"></i></button>
              </div>
              <button
                type="button"
                class="btn btn-ef-primary btn-sm ef-touch-target"
                @click="repeatAffirmation(displayedAffirmation)"
              >
                <i class="bi bi-check2-circle me-1" aria-hidden="true"></i>Said it {{ displayedAffirmation.repeat_count || 0 }}/10
              </button>
            </div>
          </div>
        </ef-section-card>

        <!-- 3. VISION BOARD -->
        <ef-section-card title="Vision Board" description="Visual cues saved privately on this device, plus a calm breathing slideshow.">
          <template #header-actions>
            <button type="button" class="btn btn-outline-primary btn-sm ef-touch-target" @click="openSlideshow" :disabled="!slideshowItems.length">
              <i class="bi bi-play-circle me-1" aria-hidden="true"></i>Visualize (5 min)
            </button>
          </template>

          <div class="row g-3">
            <div v-for="v in visionItems" :key="v.id" class="col-6 col-md-4 col-lg-3">
              <div class="border rounded-3 p-2 h-100 d-flex flex-column justify-content-between" style="background: var(--ef-bg-raised);">
                <div>
                  <img v-if="visionImageUrls[v.id]" :src="visionImageUrls[v.id]" :alt="v.title" class="w-100 rounded mb-2" style="height: 112px; object-fit: cover;" />
                  <div class="fw-semibold small">{{ v.title }}</div>
                  <div v-if="v.caption" class="ef-text-secondary mt-1">{{ v.caption }}</div>
                </div>
                <div class="text-end mt-2">
                  <button
                    type="button"
                    class="btn btn-outline-danger btn-sm ef-touch-target"
                    @click="deleteVisionItem(v)"
                    :aria-label="'Delete vision card ' + v.title"
                  ><i class="bi bi-trash" aria-hidden="true"></i></button>
                </div>
              </div>
            </div>
            <div class="col-6 col-md-4 col-lg-3">
              <button
                type="button"
                id="arenaOpenAddVisionBtn"
                class="ef-vision-add-tile w-100 h-100 p-3 text-body"
                @click="visionSheetOpen = true"
              >
                <i class="bi bi-plus-lg fs-4 mb-1" aria-hidden="true"></i>
                <span class="fw-semibold small">Add Vision Card</span>
              </button>
            </div>
          </div>
        </ef-section-card>
      </section>

      <!-- NOTES TAB (DAILY QUICK NOTE BOX) -->
      <section v-if="mode === 'notes' || mode === 'all'" aria-label="Daily Quick Note Box" class="d-flex flex-column gap-3">
        <!-- Summary Strip -->
        <div class="row g-2">
          <div class="col-4">
            <ef-stat-chip label="Entries" :value="notes.length" icon="bi-journal-text" tone="accent" />
          </div>
          <div class="col-4">
            <ef-stat-chip label="Avg Mood" :value="weeklyNoteStats.avgMood" icon="bi-emoji-smile" />
          </div>
          <div class="col-4">
            <ef-stat-chip label="Avg Energy" :value="weeklyNoteStats.avgEnergy" icon="bi-battery-charging" tone="success" />
          </div>
        </div>

        <!-- On This Day -->
        <div v-if="onThisDay.length > 0" class="ef-card p-3" style="border-left: 4px solid var(--ef-accent);">
          <div class="fw-semibold small mb-1"><i class="bi bi-clock-history me-1" aria-hidden="true"></i>On This Day</div>
          <div class="d-flex flex-wrap gap-2">
            <button
              v-for="mem in onThisDay"
              :key="'mem-' + mem.id"
              type="button"
              class="btn btn-sm btn-outline-secondary ef-touch-target"
              @click="selectNote(mem)"
            >{{ mem.local_date }} — {{ mem.title || 'Untitled Note' }}</button>
          </div>
        </div>

        <!-- Compact Composer -->
        <ef-section-card title="Daily Reflection" description="Capture quick thoughts, formulas, or post-mock lessons. Autosaves quietly.">
          <template #header-actions>
            <span class="ef-filter-chip">{{ saveStateLabel }}</span>
            <button type="button" class="btn btn-outline-secondary btn-sm ef-touch-target" @click="startNewNote">
              <i class="bi bi-plus-lg me-1" aria-hidden="true"></i>New Note
            </button>
          </template>

          <div class="row g-2 align-items-center mb-2">
            <div class="col-12 col-md-7">
              <label for="arenaQuickNoteTitle" class="visually-hidden">Note title or daily prompt</label>
              <input
                id="arenaQuickNoteTitle"
                v-model="noteDraft.title"
                type="text"
                class="form-control ef-touch-target"
                maxlength="200"
                placeholder="How did your study day go?"
                @focus="composerExpanded = true"
                @input="scheduleNoteAutosave"
              />
            </div>
            <div class="col-12 col-md-5 d-flex justify-content-md-end">
              <ef-date-pick v-model="noteDraft.local_date" label="Note date" input-id="arenaQuickNoteDate" @update:modelValue="scheduleNoteAutosave" />
            </div>
          </div>

          <div v-if="isComposerOpen" class="pt-2">
            <!-- Mood Faces & 3-Step Energy Battery + Prompt Templates -->
            <div class="d-flex flex-wrap align-items-center justify-content-between gap-3 mb-3 p-2 rounded-3 border" style="background: var(--ef-bg-raised);">
              <div class="d-flex flex-wrap align-items-center gap-3">
                <div class="d-flex align-items-center gap-1" role="group" aria-label="Mood rating">
                  <span class="ef-text-secondary fw-semibold me-1">Mood</span>
                  <button
                    v-for="m in moodOptions"
                    :key="'mood-' + m.val"
                    type="button"
                    class="btn ef-mood-face-btn border"
                    :class="noteDraft.mood === m.val ? 'btn-ef-primary' : 'btn-outline-secondary'"
                    :aria-pressed="noteDraft.mood === m.val ? 'true' : 'false'"
                    :aria-label="'Mood ' + m.val + ' out of 5 (' + m.label + ')'"
                    :title="m.val + '/5 ' + m.label"
                    @click="setMood(m.val)"
                  >{{ m.face }}</button>
                </div>

                <div class="d-flex align-items-center gap-1" role="group" aria-label="Energy battery level">
                  <span class="ef-text-secondary fw-semibold me-1">Energy</span>
                  <button
                    v-for="eb in energySteps"
                    :key="'energy-' + eb.val"
                    type="button"
                    class="btn btn-sm ef-touch-target"
                    :class="energyStepActive === eb.val ? 'btn-ef-primary' : 'btn-outline-secondary'"
                    :aria-pressed="energyStepActive === eb.val ? 'true' : 'false'"
                    :aria-label="'Energy ' + eb.label"
                    @click="setEnergy(eb.val)"
                  >
                    <i class="bi me-1" :class="eb.icon" aria-hidden="true"></i>{{ eb.label }}
                  </button>
                </div>
              </div>

              <div class="d-flex flex-wrap gap-1">
                <button type="button" class="btn btn-outline-secondary btn-sm ef-touch-target" @click="applyPromptTemplate('morning')">Morning</button>
                <button type="button" class="btn btn-outline-secondary btn-sm ef-touch-target" @click="applyPromptTemplate('mock')">Post-Mock</button>
                <button type="button" class="btn btn-outline-secondary btn-sm ef-touch-target" @click="applyPromptTemplate('evening')">Evening</button>
              </div>
            </div>

            <!-- Clean Markdown & Emoji Toolbar -->
            <div class="d-flex flex-wrap align-items-center gap-1 p-2 rounded border mb-2" style="background: var(--ef-bg-raised);">
              <button type="button" class="btn btn-outline-secondary btn-sm ef-touch-target" @click="applyToolbarFormat('bold')" aria-label="Bold text" title="Bold"><strong>B</strong></button>
              <button type="button" class="btn btn-outline-secondary btn-sm ef-touch-target" @click="applyToolbarFormat('italic')" aria-label="Italic text" title="Italic"><em>I</em></button>
              <button type="button" class="btn btn-outline-secondary btn-sm ef-touch-target" @click="applyToolbarFormat('code')" aria-label="Code inline snippet" title="Code">Code</button>
              <button type="button" class="btn btn-outline-secondary btn-sm ef-touch-target" @click="applyToolbarFormat('math')" aria-label="$x$ math inline formula" title="Math">$x$</button>
              <button type="button" class="btn btn-outline-secondary btn-sm ef-touch-target" @click="applyToolbarFormat('list')" aria-label="Bullet list item" title="Bullet list">List</button>
              <span class="vr mx-1"></span>
              <button
                v-for="em in quickEmojis"
                :key="em"
                type="button"
                class="btn btn-outline-secondary btn-sm ef-touch-target"
                @click="insertMarkdownSnippet(em + ' ', '')"
                :aria-label="'Insert emoji ' + em"
              >{{ em }}</button>
              <button
                v-if="speechSupported"
                type="button"
                class="btn btn-sm ef-touch-target ms-auto"
                :class="dictating ? 'btn-danger' : 'btn-outline-secondary'"
                @click="toggleDictation"
              >
                <i class="bi bi-mic me-1" aria-hidden="true"></i>{{ dictating ? 'Stop Mic' : 'Dictate' }}
              </button>
            </div>

            <label for="arenaNoteBody" class="visually-hidden">Note Markdown content</label>
            <textarea
              id="arenaNoteBody"
              ref="noteTextareaRef"
              v-model="noteDraft.content_md"
              rows="5"
              maxlength="20000"
              class="form-control ef-mono small mb-2"
              placeholder="Write Markdown notes, $$E = mc^2$$ formulas, or checklists..."
              @input="scheduleNoteAutosave"
            ></textarea>

            <!-- Linked Errors & Attached Images Chips -->
            <div v-if="noteDraft.linked_error_ids.length || noteDraft.attachments.length" class="d-flex flex-wrap gap-2 mb-2">
              <span v-for="eid in noteDraft.linked_error_ids" :key="'el-' + eid" class="ef-chip ef-chip--warning">
                Error #{{ eid }}
                <button type="button" class="btn-close ms-1" style="font-size: 0.65rem;" :aria-label="'Unlink error ' + eid" @click="unlinkError(eid)"></button>
              </span>
              <div v-for="att in noteDraft.attachments" :key="att.asset_key" class="border rounded p-1 d-inline-flex align-items-center gap-2 small">
                <img v-if="noteAttachmentUrls[att.asset_key]" :src="noteAttachmentUrls[att.asset_key]" :alt="att.name || 'Attached study photo'" style="height: 36px; width: 36px; object-fit: cover;" class="rounded" />
                <span>{{ att.name || 'Attachment' }}</span>
                <button type="button" class="btn btn-link btn-sm text-danger p-0" :aria-label="'Remove attachment ' + (att.name || att.asset_key)" @click="removeAttachment(att.asset_key)">
                  <i class="bi bi-x" aria-hidden="true"></i>
                </button>
              </div>
            </div>

            <ef-disclosure label="Tags, linked mistakes & photos">
              <div class="row g-2 align-items-end">
                <div class="col-12 col-md-5">
                  <label for="arenaNoteTagsInput" class="form-label small fw-semibold mb-1">Tags (comma separated)</label>
                  <input id="arenaNoteTagsInput" v-model="noteTagsText" type="text" class="form-control form-control-sm ef-touch-target" placeholder="revision, graphs, mock-1" @input="onTagsTextChanged" />
                </div>
                <div class="col-12 col-md-4">
                  <label for="arenaErrorLinkSelect" class="form-label small fw-semibold mb-1">Link Error Notebook item</label>
                  <select id="arenaErrorLinkSelect" class="form-select form-select-sm ef-touch-target" @focus="ensureErrorsLoaded" @change="linkSelectedError($event)">
                    <option value="">Select error to link...</option>
                    <option v-for="err in availableErrors" :key="err.id" :value="err.id">#{{ err.id }} — {{ err.subject || err.exam_type }} ({{ err.status }})</option>
                  </select>
                </div>
                <div class="col-12 col-md-3">
                  <ef-file-pick compact input-id="arenaNotePhotoInput" accept="image/*" label="Attach photo" @files="onNotePhotoFiles" />
                </div>
              </div>
            </ef-disclosure>

            <!-- Actions Bar -->
            <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 border-top pt-3 mt-3 mb-3">
              <div class="d-flex flex-wrap gap-2">
                <button type="button" class="btn btn-ef-primary btn-sm ef-touch-target" @click="saveNoteNow">
                  <i class="bi bi-save me-1" aria-hidden="true"></i>Save Note
                </button>
                <button type="button" class="btn btn-outline-primary btn-sm ef-touch-target" @click="sendToNotesPdf">
                  <i class="bi bi-file-earmark-pdf me-1" aria-hidden="true"></i>Send to Notes -&gt; PDF
                </button>
              </div>
              <ef-disclosure label="Export & print options">
                <div class="d-flex flex-wrap gap-2">
                  <button type="button" class="btn btn-outline-secondary btn-sm ef-touch-target" @click="downloadNoteMarkdown">
                    <i class="bi bi-download me-1" aria-hidden="true"></i>Download .md
                  </button>
                  <button type="button" class="btn btn-outline-secondary btn-sm ef-touch-target" @click="printNotePdf">
                    <i class="bi bi-printer me-1" aria-hidden="true"></i>Print PDF
                  </button>
                </div>
              </ef-disclosure>
            </div>

            <!-- Live Sanitized Preview -->
            <div v-if="noteDraft.content_md" class="border rounded-3 p-3" style="background: var(--ef-bg-raised);">
              <div class="ef-text-secondary fw-semibold mb-2">Live Preview</div>
              <ef-rich :content="noteDraft.content_md" content-format="md" :question-id="previewCacheKey" scope="arena_note" />
            </div>
          </div>
        </ef-section-card>

        <!-- Notes History with Search + Filters Sheet -->
        <ef-section-card title="Saved Notes" :description="notes.length + ' total journal entries'">
          <template #header-actions>
            <button type="button" id="arenaNotesFilterBtn" class="btn btn-outline-secondary btn-sm ef-touch-target" @click="notesFilterSheetOpen = true">
              <i class="bi bi-funnel me-1" aria-hidden="true"></i>Filters<span v-if="activeNotesFilterCount"> ({{ activeNotesFilterCount }})</span>
            </button>
          </template>

          <div class="d-flex flex-wrap align-items-center gap-2 mb-3">
            <div class="flex-grow-1" style="min-width: 220px;">
              <label for="arenaNoteSearch" class="visually-hidden">Search notes</label>
              <input id="arenaNoteSearch" v-model.trim="noteSearch" type="search" class="form-control ef-touch-target" placeholder="Search notes by title or keyword..." @keyup.enter="loadNotes" />
            </div>
            <button type="button" class="btn btn-outline-primary ef-touch-target" @click="loadNotes">Search</button>
          </div>

          <div v-if="noteTagFilter || noteDateFilter" class="d-flex flex-wrap gap-2 mb-3">
            <ef-filter-chip v-if="noteTagFilter" :label="'Tag: ' + noteTagFilter" :active="true" :removable="true" @remove="noteTagFilter = ''; loadNotes()" />
            <ef-filter-chip v-if="noteDateFilter" :label="'Date: ' + noteDateFilter" :active="true" :removable="true" @remove="noteDateFilter = ''; loadNotes()" />
          </div>

          <ef-empty-state
            v-if="notes.length === 0"
            kind="notes"
            title="No study notes yet"
            description="Write a brief takeaway after a study session or practice mock to track your clarity over time."
            primary-label="Start Today's Note"
            :examples="['Key formula takeaway', 'Error post-mortem']"
            @primary="composerExpanded = true"
            @example="(ex) => { composerExpanded = true; noteDraft.title = ex; }"
          />

          <div v-else class="d-flex flex-column gap-2">
            <div
              v-for="n in visibleNotes"
              :key="n.id"
              class="border rounded-3 p-3"
              :style="noteDraft.id === n.id ? 'border-color: var(--ef-accent); border-width: 2px;' : ''"
            >
              <div class="d-flex justify-content-between align-items-start gap-2">
                <button type="button" class="btn btn-link text-body text-start p-0 text-decoration-none fw-semibold flex-grow-1" @click="selectNote(n)">
                  {{ n.title || 'Untitled Reflection' }}
                </button>
                <button
                  type="button"
                  class="btn btn-outline-danger btn-sm ef-touch-target"
                  @click="deleteNote(n)"
                  :aria-label="'Delete note ' + (n.title || n.local_date)"
                ><i class="bi bi-trash" aria-hidden="true"></i></button>
              </div>
              <div class="ef-text-secondary d-flex flex-wrap gap-2 mt-1">
                <span>{{ n.local_date }}</span>
                <span v-if="n.mood">Mood {{ moodFace(n.mood) }} {{ n.mood }}/5</span>
                <span v-if="n.energy">Energy {{ energyText(n.energy) }}</span>
              </div>
              <div v-if="(n.tags || []).length" class="d-flex flex-wrap gap-1 mt-2">
                <span v-for="tg in n.tags" :key="tg" class="ef-filter-chip">#{{ tg }}</span>
              </div>
            </div>
            <div v-if="notes.length > noteVisibleLimit" class="text-center pt-1">
              <button type="button" class="btn btn-outline-secondary btn-sm ef-touch-target" @click="noteVisibleLimit += 30">
                Show more notes ({{ notes.length - noteVisibleLimit }} remaining)
              </button>
            </div>
          </div>
        </ef-section-card>
      </section>

      <!-- GOAL CREATE SHEET -->
      <ef-sheet :open="goalCreateSheetOpen" title="New Study Goal" subtitle="Start with a title and target date. Customize metrics if needed." @close="goalCreateSheetOpen = false">
        <form @submit.prevent="addGoal" class="d-flex flex-column gap-3">
          <div>
            <label for="arenaGoalTitle" class="form-label small fw-semibold mb-1">Goal title</label>
            <input id="arenaGoalTitle" v-model.trim="goalDraft.title" type="text" class="form-control ef-touch-target" maxlength="220" placeholder="e.g., Reach 80% accuracy in Algorithms" required />
          </div>
          <div>
            <div class="form-label small fw-semibold mb-1">Target date (optional)</div>
            <ef-date-pick v-model="goalDraft.target_date" label="Target date" input-id="arenaGoalDate" />
          </div>
          <ef-disclosure label="More options (metric, target, why)">
            <div class="d-flex flex-column gap-2">
              <div class="row g-2">
                <div class="col-7">
                  <label for="arenaGoalMetric" class="form-label small fw-semibold mb-1">Progress metric</label>
                  <select id="arenaGoalMetric" v-model="goalDraft.metric_type" class="form-select form-select-sm ef-touch-target">
                    <option value="manual">Manual target</option>
                    <option value="tests_completed">Tests completed</option>
                    <option value="questions_solved">Questions solved</option>
                    <option value="study_hours">Study hours</option>
                    <option value="accuracy_pct">Accuracy %</option>
                    <option value="avg_score">Average Test Score %</option>
                  </select>
                </div>
                <div class="col-5">
                  <label for="arenaGoalTarget" class="form-label small fw-semibold mb-1">Target</label>
                  <input id="arenaGoalTarget" v-model.number="goalDraft.target_value" type="number" min="1" max="100000" step="0.5" class="form-control form-control-sm ef-touch-target" />
                </div>
              </div>
              <div>
                <label for="arenaGoalWhy" class="form-label small fw-semibold mb-1">Why this matters</label>
                <input id="arenaGoalWhy" v-model.trim="goalDraft.why" type="text" class="form-control form-control-sm ef-touch-target" maxlength="300" placeholder="Personal motivation (optional)" />
              </div>
            </div>
          </ef-disclosure>
          <button type="submit" class="btn btn-ef-primary ef-touch-target">Add Goal</button>
        </form>
      </ef-sheet>

      <!-- GOAL DETAIL SHEET -->
      <ef-sheet :open="Boolean(selectedGoal)" :title="selectedGoal ? selectedGoal.title : ''" subtitle="Track steps, update status, or adjust progress." @close="selectedGoalId = null">
        <div v-if="selectedGoal" class="d-flex flex-column gap-3">
          <div class="d-flex align-items-center justify-content-between gap-2 p-3 rounded-3 border" style="background: var(--ef-bg-raised);">
            <div>
              <div class="fw-semibold">{{ selectedGoal.effective_value ?? selectedGoal.current_value ?? 0 }} / {{ selectedGoal.target_value }}</div>
              <div class="ef-text-secondary">{{ metricLabel(selectedGoal.metric_type) }}<span v-if="selectedGoal.target_date"> &middot; {{ daysLeftLabel(selectedGoal) }}</span></div>
            </div>
            <ef-progress-ring :percent="goalProgressPct(selectedGoal)" :size="60" :stroke="5" :label="goalProgressPct(selectedGoal) + '%'" />
          </div>

          <p v-if="selectedGoal.why" class="ef-text-secondary mb-0">Why: {{ selectedGoal.why }}</p>

          <div class="d-flex flex-wrap align-items-center justify-content-between gap-2">
            <ef-segmented :options="goalStatuses" :model-value="selectedGoal.status" @update:modelValue="(st) => updateGoalStatus(selectedGoal, st)" />
            <div class="d-flex gap-2">
              <button
                v-if="selectedGoal.metric_type === 'manual'"
                type="button"
                class="btn btn-ef-primary btn-sm ef-touch-target"
                @click="stepGoalValue(selectedGoal, 1)"
              >+1 Step</button>
              <button
                type="button"
                class="btn btn-outline-danger btn-sm ef-touch-target"
                :aria-label="'Delete goal ' + selectedGoal.title"
                @click="deleteGoal(selectedGoal)"
              ><i class="bi bi-trash me-1" aria-hidden="true"></i>Delete</button>
            </div>
          </div>

          <div class="border-top pt-3">
            <h3 class="ef-h3 mb-2">Milestones</h3>
            <div v-if="(selectedGoal.milestones || []).length === 0" class="ef-text-secondary mb-2">No steps added yet.</div>
            <div v-else class="d-flex flex-column gap-2 mb-3">
              <div v-for="m in selectedGoal.milestones" :key="m.id" class="d-flex align-items-center justify-content-between gap-2 border rounded p-2">
                <div class="form-check mb-0">
                  <input :id="'ms-' + m.id" class="form-check-input" type="checkbox" :checked="m.done" @change="toggleMilestone(m)" />
                  <label :for="'ms-' + m.id" class="form-check-label" :class="m.done ? 'text-decoration-line-through text-muted' : ''">{{ m.title }}</label>
                </div>
                <button type="button" class="btn btn-outline-danger btn-sm ef-touch-target" @click="deleteMilestone(m)" :aria-label="'Delete milestone ' + m.title">
                  <i class="bi bi-trash" aria-hidden="true"></i>
                </button>
              </div>
            </div>

            <form @submit.prevent="addMilestone(selectedGoal)" class="input-group">
              <label for="arenaMilestoneInput" class="visually-hidden">Add milestone step</label>
              <input
                id="arenaMilestoneInput"
                v-model.trim="milestoneDrafts[selectedGoal.id]"
                type="text"
                class="form-control ef-touch-target"
                placeholder="Add a milestone step..."
                :aria-label="'Add milestone for ' + selectedGoal.title"
              />
              <button type="submit" class="btn btn-outline-primary ef-touch-target">Add Step</button>
            </form>
          </div>
        </div>
      </ef-sheet>

      <!-- MANAGE AFFIRMATIONS SHEET -->
      <ef-sheet :open="affSheetOpen" title="Manage Affirmations" subtitle="Pin your favorite line or repeat affirmations to reinforce calm focus." @close="affSheetOpen = false">
        <form @submit.prevent="addAffirmation" class="d-flex flex-column gap-2 mb-3">
          <div>
            <label for="arenaAffInput" class="form-label small fw-semibold mb-1">New affirmation</label>
            <input id="arenaAffInput" v-model.trim="affDraft.text" type="text" class="form-control ef-touch-target" maxlength="280" placeholder="e.g., I stay steady under time pressure." required />
          </div>
          <div class="d-flex gap-2">
            <select id="arenaAffCategory" v-model="affDraft.category" class="form-select ef-touch-target" aria-label="Affirmation category">
              <option value="focus">Focus</option>
              <option value="calm">Calm</option>
              <option value="clarity">Clarity</option>
              <option value="confidence">Confidence</option>
            </select>
            <button type="submit" class="btn btn-ef-primary ef-touch-target">Save</button>
          </div>
        </form>

        <div v-if="affirmations.length === 0" class="ef-text-secondary">No affirmations yet.</div>
        <div v-else class="d-flex flex-column gap-2">
          <div v-for="a in affirmations" :key="a.id" class="border rounded-3 p-2 d-flex justify-content-between align-items-center gap-2">
            <div>
              <div class="fw-semibold small">{{ a.text }}</div>
              <div class="ef-text-secondary">{{ a.category }} &middot; Repeated {{ a.repeat_count || 0 }}/10</div>
            </div>
            <div class="d-flex gap-1">
              <button type="button" class="btn btn-outline-secondary btn-sm ef-touch-target" @click="toggleAffirmationPin(a)" :aria-label="(a.pinned ? 'Unpin ' : 'Pin ') + a.text">
                <i class="bi" :class="a.pinned ? 'bi-pin-angle-fill text-primary' : 'bi-pin-angle'" aria-hidden="true"></i>
              </button>
              <button type="button" class="btn btn-outline-danger btn-sm ef-touch-target" @click="deleteAffirmation(a)" :aria-label="'Delete affirmation ' + a.text">
                <i class="bi bi-trash" aria-hidden="true"></i>
              </button>
            </div>
          </div>
        </div>
      </ef-sheet>

      <!-- ADD VISION CARD SHEET -->
      <ef-sheet :open="visionSheetOpen" title="Add Vision Card" subtitle="Photos stay locally in your browser's storage." @close="visionSheetOpen = false">
        <form @submit.prevent="addVisionItem" class="d-flex flex-column gap-3">
          <div>
            <label for="arenaVisionTitle" class="form-label small fw-semibold mb-1">Vision headline</label>
            <input id="arenaVisionTitle" v-model.trim="visionDraft.title" type="text" class="form-control ef-touch-target" maxlength="160" placeholder="e.g., Top 100 All India Rank" required />
          </div>
          <div>
            <label for="arenaVisionCaption" class="form-label small fw-semibold mb-1">Short caption (optional)</label>
            <input id="arenaVisionCaption" v-model.trim="visionDraft.caption" type="text" class="form-control ef-touch-target" maxlength="220" placeholder="Consistent daily execution" />
          </div>
          <div>
            <ef-file-pick
              input-id="arenaVisionFile"
              accept="image/*"
              :label="visionDraft.pendingFile ? ('Selected: ' + visionDraft.pendingFile.name) : 'Choose local photo (optional)'"
              @files="onVisionFilesSelected"
            />
          </div>
          <button type="submit" class="btn btn-ef-primary ef-touch-target">Add Card</button>
        </form>
      </ef-sheet>

      <!-- NOTES FILTERS SHEET -->
      <ef-sheet :open="notesFilterSheetOpen" title="Filter Notes" subtitle="Narrow your journal history by tag or date." @close="notesFilterSheetOpen = false">
        <div class="d-flex flex-column gap-3">
          <div>
            <label for="arenaNoteTagFilter" class="form-label small fw-semibold mb-1">Tag</label>
            <input id="arenaNoteTagFilter" v-model.trim="noteTagFilter" type="text" class="form-control ef-touch-target" placeholder="e.g., mock, dp" />
          </div>
          <div>
            <div class="form-label small fw-semibold mb-1">Date</div>
            <ef-date-pick v-model="noteDateFilter" label="Filter date" input-id="arenaNoteDateFilter" />
          </div>
          <div class="d-flex gap-2">
            <button type="button" class="btn btn-ef-primary ef-touch-target" @click="notesFilterSheetOpen = false; loadNotes()">Apply Filters</button>
            <button type="button" class="btn btn-outline-secondary ef-touch-target" @click="noteTagFilter = ''; noteDateFilter = ''; notesFilterSheetOpen = false; loadNotes()">Clear</button>
          </div>
        </div>
      </ef-sheet>

      <!-- VISUALIZE SLIDESHOW MODAL -->
      <div
        v-if="showSlideshow"
        class="modal d-block"
        style="background: rgba(15, 23, 42, 0.78); z-index: 1080;"
        role="dialog"
        aria-modal="true"
        aria-label="Visualization Slideshow"
      >
        <div class="modal-dialog modal-dialog-centered modal-lg">
          <div class="modal-content">
            <div class="modal-header">
              <h2 class="modal-title h5 fw-bold mb-0">Calm Visualization Slideshow</h2>
              <button type="button" class="btn-close" aria-label="Close slideshow" @click="closeSlideshow"></button>
            </div>
            <div class="modal-body text-center py-4">
              <div class="d-flex justify-content-center align-items-center gap-3 mb-3">
                <div class="ef-arena-breathe-circle rounded-circle border border-primary border-3 d-flex align-items-center justify-content-center fw-semibold small" style="width: 84px; height: 84px;">
                  {{ breatheLabel }}
                </div>
                <div class="text-start">
                  <div class="ef-text-secondary">Session timer</div>
                  <div class="h4 ef-mono ef-tabular mb-0">{{ formatTimer(slideshowRemainingSec) }}</div>
                  <div class="btn-group btn-group-sm mt-1" role="group" aria-label="Slideshow duration">
                    <button type="button" class="btn ef-touch-target" :class="slideshowDuration === 60 ? 'btn-primary' : 'btn-outline-secondary'" @click="setSlideshowDuration(60)">1m</button>
                    <button type="button" class="btn ef-touch-target" :class="slideshowDuration === 120 ? 'btn-primary' : 'btn-outline-secondary'" @click="setSlideshowDuration(120)">2m</button>
                    <button type="button" class="btn ef-touch-target" :class="slideshowDuration === 300 ? 'btn-primary' : 'btn-outline-secondary'" @click="setSlideshowDuration(300)">5m</button>
                  </div>
                </div>
              </div>

              <div v-if="currentSlide" class="p-4 border rounded bg-body-tertiary">
                <img v-if="currentSlide.imageUrl" :src="currentSlide.imageUrl" :alt="currentSlide.title" class="rounded mb-3" style="max-height: 220px; max-width: 100%; object-fit: contain;" />
                <div class="ef-chip ef-chip--accent mb-2">{{ currentSlide.kind }}</div>
                <h3 class="h4 fw-bold mb-1">{{ currentSlide.title }}</h3>
                <p v-if="currentSlide.caption" class="text-muted mb-0">{{ currentSlide.caption }}</p>
              </div>
            </div>
            <div class="modal-footer justify-content-between">
              <div class="d-flex gap-2">
                <button type="button" class="btn btn-outline-secondary btn-sm ef-touch-target" @click="prevSlide">Previous</button>
                <button type="button" class="btn btn-outline-secondary btn-sm ef-touch-target" @click="nextSlide">Next</button>
                <button type="button" class="btn btn-outline-primary btn-sm ef-touch-target" @click="slideshowPaused = !slideshowPaused">{{ slideshowPaused ? 'Resume' : 'Pause' }}</button>
              </div>
              <button type="button" class="btn btn-ef-primary btn-sm ef-touch-target" @click="closeSlideshow">Done</button>
            </div>
          </div>
        </div>
      </div>
    </div>
  `,
  setup(props, { emit }) {
    const { ref, reactive, computed, onMounted, onUnmounted } = Vue;
    const router = VueRouter.useRouter();

    const goals = ref([]);
    const goalFilter = ref("all");
    const goalFilters = [
      { id: "all", label: "All" },
      { id: "active", label: "Active" },
      { id: "achieved", label: "Achieved" },
      { id: "parked", label: "Parked" },
    ];
    const goalStatuses = [
      { id: "active", label: "Active" },
      { id: "achieved", label: "Achieved" },
      { id: "parked", label: "Parked" },
    ];
    const goalCreateSheetOpen = ref(false);
    const selectedGoalId = ref(null);
    const selectedGoal = computed(() => goals.value.find((g) => g.id === selectedGoalId.value) || null);
    const goalDraft = reactive({
      title: "",
      why: "",
      metric_type: "manual",
      target_value: 10,
      target_date: "",
    });
    const milestoneDrafts = reactive({});

    const affirmations = ref([]);
    const affDraft = reactive({ text: "", category: "focus" });
    const affIndex = ref(0);
    const affSheetOpen = ref(false);

    const visionItems = ref([]);
    const visionDraft = reactive({ title: "", caption: "", pendingFile: null });
    const visionImageUrls = reactive({});
    const visionSheetOpen = ref(false);

    // Slideshow state
    const showSlideshow = ref(false);
    const slideshowPaused = ref(false);
    const slideshowDuration = ref(300);
    const slideshowRemainingSec = ref(300);
    const slideIdx = ref(0);
    const breatheTick = ref(0);
    let slideshowIv = null;

    // Quick Note state
    const notes = ref([]);
    const onThisDay = ref([]);
    const noteSearch = ref("");
    const noteTagFilter = ref("");
    const noteDateFilter = ref("");
    const notesFilterSheetOpen = ref(false);
    const composerExpanded = ref(false);
    const availableErrors = ref([]);
    let errorsLoaded = false;
    const saveStateLabel = ref("Saved");
    const noteTextareaRef = ref(null);
    const noteAttachmentUrls = reactive({});
    const noteVisibleLimit = ref(30);
    const visibleNotes = computed(() => notes.value.slice(0, noteVisibleLimit.value));
    const quickEmojis = ["🔥", "💡", "✅", "🧠", "💪"];
    const moodOptions = [
      { val: 1, face: "😫", label: "Drained" },
      { val: 2, face: "😕", label: "Low" },
      { val: 3, face: "😐", label: "Steady" },
      { val: 4, face: "🙂", label: "Good" },
      { val: 5, face: "🤩", label: "Great" },
    ];
    const energySteps = [
      { val: 1, label: "Low", icon: "bi-battery" },
      { val: 3, label: "Medium", icon: "bi-battery-half" },
      { val: 5, label: "Full", icon: "bi-battery-full" },
    ];

    const noteDraft = reactive({
      id: null,
      local_date: props.selectedDate || props.todayIso,
      title: "",
      content_md: "",
      mood: 4,
      energy: 3,
      tags: [],
      linked_error_ids: [],
      attachments: [],
    });
    const noteTagsText = ref("");
    let autosaveTimer = null;

    const SpeechRecCtor = typeof window !== "undefined" ? (window.SpeechRecognition || window.webkitSpeechRecognition || null) : null;
    const speechSupported = Boolean(SpeechRecCtor);
    const dictating = ref(false);
    let speechRec = null;

    function effectiveUserId() {
      return Number(props.userId || store.user?.id || 0);
    }

    const filteredGoals = computed(() => {
      if (goalFilter.value === "all") return goals.value;
      return goals.value.filter((g) => g.status === goalFilter.value);
    });

    const activeAffirmations = computed(() => {
      const list = affirmations.value.filter((x) => x.active !== false);
      const pinned = list.filter((x) => x.pinned);
      const rest = list.filter((x) => !x.pinned);
      return pinned.concat(rest);
    });

    const displayedAffirmation = computed(() => {
      if (!activeAffirmations.value.length) return null;
      return activeAffirmations.value[affIndex.value % activeAffirmations.value.length];
    });

    const isComposerOpen = computed(() => {
      return Boolean(composerExpanded.value || noteDraft.id || noteDraft.title || noteDraft.content_md);
    });

    const activeNotesFilterCount = computed(() => {
      let c = 0;
      if (noteTagFilter.value) c += 1;
      if (noteDateFilter.value) c += 1;
      return c;
    });

    const energyStepActive = computed(() => {
      const e = Number(noteDraft.energy || 3);
      if (e <= 2) return 1;
      if (e >= 4) return 5;
      return 3;
    });

    const weeklyNoteStats = computed(() => {
      const moods = notes.value.map((n) => Number(n.mood || 0)).filter((v) => v > 0);
      const energies = notes.value.map((n) => Number(n.energy || 0)).filter((v) => v > 0);
      const avg = (arr) => (arr.length ? (arr.reduce((a, b) => a + b, 0) / arr.length).toFixed(1) : "—");
      return { avgMood: avg(moods), avgEnergy: avg(energies) };
    });

    const previewCacheKey = computed(() => {
      const s = noteDraft.content_md || "";
      let h = 2166136261;
      for (let i = 0; i < s.length; i++) {
        h ^= s.charCodeAt(i);
        h = (h * 16777619) >>> 0;
      }
      return `arena_note_${noteDraft.id || "new"}_${h}`;
    });

    const slideshowItems = computed(() => {
      const out = [];
      for (const v of visionItems.value) {
        out.push({
          kind: "Vision",
          title: v.title,
          caption: v.caption || "",
          imageUrl: visionImageUrls[v.id] || v.image_url || "",
        });
      }
      for (const a of affirmations.value.filter((x) => x.active !== false)) {
        out.push({
          kind: "Affirmation",
          title: a.text,
          caption: `${a.repeat_count || 0} repeats reinforced`,
          imageUrl: "",
        });
      }
      return out;
    });

    const currentSlide = computed(() => {
      if (!slideshowItems.value.length) return null;
      return slideshowItems.value[slideIdx.value % slideshowItems.value.length];
    });

    const breatheLabel = computed(() => {
      const phase = breatheTick.value % 14;
      if (phase < 4) return "Inhale";
      if (phase < 8) return "Hold";
      return "Exhale";
    });

    function goalProgressPct(g) {
      if (g && g.progress_pct != null) return Math.min(100, Math.max(0, Math.round(Number(g.progress_pct))));
      const cur = Number(g?.effective_value ?? g?.current_value ?? 0);
      const tgt = Math.max(0.01, Number(g?.target_value ?? 100));
      return Math.min(100, Math.max(0, Math.round((cur / tgt) * 100)));
    }

    function doneMilestonesCount(g) {
      return (g?.milestones || []).filter((m) => m.done).length;
    }

    function daysLeftLabel(g) {
      if (!g?.target_date) return "";
      const tgt = new Date(`${g.target_date}T00:00:00`);
      const base = new Date(`${props.todayIso}T00:00:00`);
      const diff = Math.round((tgt.getTime() - base.getTime()) / 86400000);
      if (diff < 0) return `${Math.abs(diff)}d overdue`;
      if (diff === 0) return "Due today";
      return `${diff}d left`;
    }

    function metricLabel(mt) {
      const map = {
        manual: "Manual",
        tests_completed: "Auto: Tests",
        questions_solved: "Auto: Questions",
        study_hours: "Auto: Study hrs",
        accuracy_pct: "Auto: Accuracy %",
        avg_score: "Auto: Avg Score %",
      };
      return map[mt] || mt;
    }

    function moodFace(val) {
      const m = moodOptions.find((x) => x.val === Number(val));
      return m ? m.face : "🙂";
    }

    function energyText(val) {
      const n = Number(val || 3);
      if (n <= 2) return "Low";
      if (n >= 4) return "Full";
      return "Medium";
    }

    function formatTimer(sec) {
      const s = Math.max(0, Number(sec || 0));
      const m = Math.floor(s / 60);
      const r = s % 60;
      return `${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
    }

    function openGoalCreateSheet(presetTitle) {
      if (typeof presetTitle === "string" && presetTitle) goalDraft.title = presetTitle;
      goalCreateSheetOpen.value = true;
    }

    function openGoalDetail(g) {
      selectedGoalId.value = g.id;
    }

    async function loadManifestData() {
      try {
        const [gData, aData, vData] = await Promise.all([
          api.get("/api/arena/goals"),
          api.get("/api/arena/affirmations"),
          api.get("/api/arena/vision"),
        ]);
        goals.value = gData.goals || [];
        affirmations.value = aData.affirmations || [];
        visionItems.value = vData.items || [];
        const uid = effectiveUserId();
        if (uid && typeof localDb !== "undefined" && localDb.getNotesImageUrl) {
          for (const v of visionItems.value) {
            if (v.image_key && !visionImageUrls[v.id]) {
              const url = await localDb.getNotesImageUrl(uid, v.image_key);
              if (url) visionImageUrls[v.id] = url;
            }
          }
        }
      } catch (e) {
        store.toast(e.message || "Failed to load manifestation items", "danger");
      }
    }

    async function addGoal() {
      if (!goalDraft.title) return;
      try {
        const res = await api.post("/api/arena/goals", {
          title: goalDraft.title,
          why: goalDraft.why || null,
          metric_type: goalDraft.metric_type,
          target_value: Number(goalDraft.target_value || 10),
          target_date: goalDraft.target_date || null,
        });
        goals.value.unshift(res.goal);
        goalDraft.title = "";
        goalDraft.why = "";
        goalDraft.target_date = "";
        goalCreateSheetOpen.value = false;
      } catch (e) {
        store.toast(e.message || "Could not add goal", "danger");
      }
    }

    async function stepGoalValue(goal, delta) {
      try {
        const nextVal = Math.max(0, Number(goal.current_value || 0) + delta);
        const res = await api.patch(`/api/arena/goals/${goal.id}`, { current_value: nextVal });
        Object.assign(goal, res.goal);
      } catch (e) {
        store.toast(e.message || "Could not update goal", "danger");
      }
    }

    async function updateGoalStatus(goal, status) {
      try {
        const res = await api.patch(`/api/arena/goals/${goal.id}`, { status });
        Object.assign(goal, res.goal);
      } catch (e) {
        store.toast(e.message || "Could not update goal status", "danger");
      }
    }

    async function deleteGoal(goal) {
      try {
        await api.del(`/api/arena/goals/${goal.id}`);
        goals.value = goals.value.filter((g) => g.id !== goal.id);
        if (selectedGoalId.value === goal.id) selectedGoalId.value = null;
      } catch (e) {
        store.toast(e.message || "Could not delete goal", "danger");
      }
    }

    async function addMilestone(goal) {
      const title = (milestoneDrafts[goal.id] || "").trim();
      if (!title) return;
      try {
        const res = await api.post(`/api/arena/goals/${goal.id}/milestones`, { title });
        if (!Array.isArray(goal.milestones)) goal.milestones = [];
        goal.milestones.push(res.milestone);
        milestoneDrafts[goal.id] = "";
      } catch (e) {
        store.toast(e.message || "Could not add milestone", "danger");
      }
    }

    async function toggleMilestone(m) {
      try {
        const res = await api.patch(`/api/arena/milestones/${m.id}`, { done: !m.done });
        Object.assign(m, res.milestone);
      } catch (e) {
        store.toast(e.message || "Could not update milestone", "danger");
      }
    }

    async function deleteMilestone(m) {
      try {
        await api.del(`/api/arena/milestones/${m.id}`);
        for (const g of goals.value) {
          if (Array.isArray(g.milestones)) {
            g.milestones = g.milestones.filter((x) => x.id !== m.id);
          }
        }
      } catch (e) {
        store.toast(e.message || "Could not delete milestone", "danger");
      }
    }

    function prevAffirmation() {
      if (!activeAffirmations.value.length) return;
      affIndex.value = (affIndex.value - 1 + activeAffirmations.value.length) % activeAffirmations.value.length;
    }

    function nextAffirmation() {
      if (!activeAffirmations.value.length) return;
      affIndex.value = (affIndex.value + 1) % activeAffirmations.value.length;
    }

    async function addAffirmation() {
      if (!affDraft.text) return;
      try {
        const res = await api.post("/api/arena/affirmations", {
          text: affDraft.text,
          category: affDraft.category,
        });
        affirmations.value.unshift(res.affirmation);
        affDraft.text = "";
        affIndex.value = 0;
        emit("affirmation-updated");
      } catch (e) {
        store.toast(e.message || "Could not save affirmation", "danger");
      }
    }

    async function toggleAffirmationPin(a) {
      try {
        const res = await api.patch(`/api/arena/affirmations/${a.id}`, { pinned: !a.pinned });
        Object.assign(a, res.affirmation);
        emit("affirmation-updated");
      } catch (e) {
        store.toast(e.message || "Could not update affirmation", "danger");
      }
    }

    async function repeatAffirmation(a) {
      try {
        const res = await api.post(`/api/arena/affirmations/${a.id}/repeat`, {});
        Object.assign(a, res.affirmation);
        emit("affirmation-updated");
      } catch (e) {
        store.toast(e.message || "Could not repeat affirmation", "danger");
      }
    }

    async function deleteAffirmation(a) {
      try {
        await api.del(`/api/arena/affirmations/${a.id}`);
        affirmations.value = affirmations.value.filter((x) => x.id !== a.id);
        emit("affirmation-updated");
      } catch (e) {
        store.toast(e.message || "Could not delete affirmation", "danger");
      }
    }

    function onVisionFilesSelected(files) {
      visionDraft.pendingFile = files && files[0] ? files[0] : null;
    }

    async function addVisionItem() {
      if (!visionDraft.title) return;
      const uid = effectiveUserId();
      let imageKey = null;
      if (visionDraft.pendingFile && uid && typeof localDb !== "undefined" && localDb.saveNotesImage) {
        imageKey = `vision_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
        try {
          await localDb.saveNotesImage(uid, imageKey, visionDraft.pendingFile);
        } catch (err) {
          store.toast(err.message || "Could not store vision photo locally", "warning");
          imageKey = null;
        }
      }
      try {
        const res = await api.post("/api/arena/vision", {
          title: visionDraft.title,
          caption: visionDraft.caption || null,
          image_key: imageKey,
        });
        visionItems.value.push(res.item);
        if (imageKey && uid && typeof localDb !== "undefined" && localDb.getNotesImageUrl) {
          const url = await localDb.getNotesImageUrl(uid, imageKey);
          if (url) visionImageUrls[res.item.id] = url;
        }
        visionDraft.title = "";
        visionDraft.caption = "";
        visionDraft.pendingFile = null;
        visionSheetOpen.value = false;
      } catch (e) {
        store.toast(e.message || "Could not add vision card", "danger");
      }
    }

    async function deleteVisionItem(v) {
      try {
        await api.del(`/api/arena/vision/${v.id}`);
        visionItems.value = visionItems.value.filter((x) => x.id !== v.id);
      } catch (e) {
        store.toast(e.message || "Could not delete vision card", "danger");
      }
    }

    function openSlideshow() {
      if (!slideshowItems.value.length) return;
      slideIdx.value = 0;
      slideshowPaused.value = false;
      slideshowRemainingSec.value = slideshowDuration.value;
      showSlideshow.value = true;
      startSlideshowTimer();
    }

    function setSlideshowDuration(sec) {
      slideshowDuration.value = sec;
      slideshowRemainingSec.value = sec;
    }

    function startSlideshowTimer() {
      if (slideshowIv) clearInterval(slideshowIv);
      slideshowIv = setInterval(() => {
        if (!showSlideshow.value || slideshowPaused.value) return;
        breatheTick.value += 1;
        if (breatheTick.value % 7 === 0 && slideshowItems.value.length > 1) {
          slideIdx.value = (slideIdx.value + 1) % slideshowItems.value.length;
        }
        if (slideshowRemainingSec.value > 0) {
          slideshowRemainingSec.value -= 1;
        } else {
          slideshowPaused.value = true;
        }
      }, 1000);
    }

    function prevSlide() {
      if (!slideshowItems.value.length) return;
      slideIdx.value = (slideIdx.value - 1 + slideshowItems.value.length) % slideshowItems.value.length;
    }

    function nextSlide() {
      if (!slideshowItems.value.length) return;
      slideIdx.value = (slideIdx.value + 1) % slideshowItems.value.length;
    }

    function closeSlideshow() {
      showSlideshow.value = false;
      if (slideshowIv) {
        clearInterval(slideshowIv);
        slideshowIv = null;
      }
    }

    async function loadNotes() {
      try {
        const params = new URLSearchParams();
        if (noteSearch.value) params.set("q", noteSearch.value);
        if (noteTagFilter.value) params.set("tag", noteTagFilter.value);
        if (noteDateFilter.value) params.set("date", noteDateFilter.value);
        const qs = params.toString() ? `?${params.toString()}` : "";
        const data = await api.get(`/api/arena/notes${qs}`);
        notes.value = data.notes || [];
        onThisDay.value = data.on_this_day || [];
      } catch (e) {
        store.toast(e.message || "Could not load notes", "danger");
      }
    }

    async function hydrateAttachmentUrls(attachments) {
      const uid = effectiveUserId();
      if (!uid || typeof localDb === "undefined" || !localDb.getNotesImageUrl) return;
      for (const att of attachments || []) {
        if (att.asset_key && !noteAttachmentUrls[att.asset_key]) {
          const url = await localDb.getNotesImageUrl(uid, att.asset_key);
          if (url) noteAttachmentUrls[att.asset_key] = url;
        }
      }
    }

    function selectNote(n) {
      composerExpanded.value = true;
      noteDraft.id = n.id;
      noteDraft.local_date = n.local_date || props.todayIso;
      noteDraft.title = n.title || "";
      noteDraft.content_md = n.content_md || "";
      noteDraft.mood = n.mood ?? 4;
      noteDraft.energy = n.energy ?? 3;
      noteDraft.tags = Array.isArray(n.tags) ? n.tags.slice() : [];
      noteDraft.linked_error_ids = Array.isArray(n.linked_error_ids) ? n.linked_error_ids.slice() : [];
      noteDraft.attachments = Array.isArray(n.attachments) ? n.attachments.slice() : [];
      noteTagsText.value = noteDraft.tags.join(", ");
      saveStateLabel.value = "Loaded";
      hydrateAttachmentUrls(noteDraft.attachments);
    }

    function startNewNote() {
      if (autosaveTimer) clearTimeout(autosaveTimer);
      composerExpanded.value = true;
      noteDraft.id = null;
      noteDraft.local_date = props.selectedDate || props.todayIso;
      noteDraft.title = "";
      noteDraft.content_md = "";
      noteDraft.mood = 4;
      noteDraft.energy = 3;
      noteDraft.tags = [];
      noteDraft.linked_error_ids = [];
      noteDraft.attachments = [];
      noteTagsText.value = "";
      saveStateLabel.value = "Draft";
    }

    function scheduleNoteAutosave() {
      composerExpanded.value = true;
      saveStateLabel.value = "Saving...";
      if (autosaveTimer) clearTimeout(autosaveTimer);
      autosaveTimer = setTimeout(() => {
        saveNoteNow();
      }, 1000);
    }

    function onTagsTextChanged() {
      noteDraft.tags = noteTagsText.value
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean)
        .slice(0, 20);
      scheduleNoteAutosave();
    }

    function setMood(m) {
      noteDraft.mood = m;
      scheduleNoteAutosave();
    }

    function setEnergy(e) {
      noteDraft.energy = e;
      scheduleNoteAutosave();
    }

    function applyPromptTemplate(kind) {
      const templates = {
        morning: "## Morning Intention\n- Top 1 non-negotiable goal today:\n- Potential distraction to guard against:\n",
        mock: "## Post-Mock Review\n- Score & accuracy takeaways:\n- Silly mistakes vs concept gaps:\n- Formula to drill tonight: $E = $\n",
        evening: "## Evening Shutdown\n- Completed wins:\n- Carried forward to tomorrow:\n- One calm breath before rest.\n",
      };
      const tpl = templates[kind] || "";
      if (!tpl) return;
      noteDraft.content_md = noteDraft.content_md ? `${noteDraft.content_md.trimEnd()}\n\n${tpl}` : tpl;
      if (!noteDraft.title) {
        noteDraft.title = kind === "morning" ? "Morning Intention" : kind === "mock" ? "Post-Mock Review" : "Evening Shutdown";
      }
      scheduleNoteAutosave();
    }

    function applyToolbarFormat(kind) {
      if (kind === "bold") return insertMarkdownSnippet("**", "**");
      if (kind === "italic") return insertMarkdownSnippet("*", "*");
      if (kind === "code") return insertMarkdownSnippet("\x60", "\x60");
      if (kind === "math") return insertMarkdownSnippet("$", "$");
      if (kind === "list") return insertMarkdownSnippet("\n- ", "");
    }

    function insertMarkdownSnippet(prefix, suffix) {
      const ta = noteTextareaRef.value;
      const val = noteDraft.content_md || "";
      if (!ta || typeof ta.selectionStart !== "number") {
        noteDraft.content_md = val + prefix + suffix;
        scheduleNoteAutosave();
        return;
      }
      const start = ta.selectionStart;
      const end = ta.selectionEnd;
      const selected = val.slice(start, end) || (prefix === "$" ? "x" : "");
      noteDraft.content_md = val.slice(0, start) + prefix + selected + suffix + val.slice(end);
      scheduleNoteAutosave();
    }

    async function ensureErrorsLoaded() {
      if (errorsLoaded) return;
      errorsLoaded = true;
      try {
        const res = await api.get("/api/errors?type=all&per_page=50");
        availableErrors.value = res.errors || [];
      } catch (_) {}
    }

    function linkSelectedError(ev) {
      const idNum = Number(ev.target?.value || 0);
      if (idNum > 0 && !noteDraft.linked_error_ids.includes(idNum)) {
        noteDraft.linked_error_ids.push(idNum);
        scheduleNoteAutosave();
      }
      if (ev.target) ev.target.value = "";
    }

    function unlinkError(eid) {
      noteDraft.linked_error_ids = noteDraft.linked_error_ids.filter((x) => x !== eid);
      scheduleNoteAutosave();
    }

    async function onNotePhotoFiles(files) {
      const file = files && files[0];
      if (!file) return;
      const uid = effectiveUserId();
      if (!uid || typeof localDb === "undefined" || !localDb.saveNotesImage) {
        store.toast("Local storage unavailable for photo attachment.", "warning");
        return;
      }
      const key = `arena_note_img_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
      try {
        await localDb.saveNotesImage(uid, key, file);
        const url = await localDb.getNotesImageUrl(uid, key);
        if (url) noteAttachmentUrls[key] = url;
        noteDraft.attachments.push({ asset_key: key, name: (file.name || "photo").slice(0, 80) });
        scheduleNoteAutosave();
      } catch (e) {
        store.toast(e.message || "Could not attach photo", "danger");
      }
    }

    function removeAttachment(assetKey) {
      noteDraft.attachments = noteDraft.attachments.filter((a) => a.asset_key !== assetKey);
      scheduleNoteAutosave();
    }

    function toggleDictation() {
      if (!SpeechRecCtor) return;
      if (dictating.value && speechRec) {
        speechRec.stop();
        dictating.value = false;
        return;
      }
      try {
        speechRec = new SpeechRecCtor();
        speechRec.continuous = true;
        speechRec.interimResults = false;
        speechRec.onresult = (event) => {
          let chunk = "";
          for (let i = event.resultIndex; i < event.results.length; i++) {
            if (event.results[i].isFinal) chunk += event.results[i][0].transcript + " ";
          }
          if (chunk.trim()) {
            noteDraft.content_md = (noteDraft.content_md ? noteDraft.content_md + " " : "") + chunk.trim();
            scheduleNoteAutosave();
          }
        };
        speechRec.onend = () => { dictating.value = false; };
        speechRec.onerror = () => { dictating.value = false; };
        speechRec.start();
        dictating.value = true;
      } catch (_) {
        dictating.value = false;
      }
    }

    async function saveNoteNow() {
      if (autosaveTimer) {
        clearTimeout(autosaveTimer);
        autosaveTimer = null;
      }
      if (!noteDraft.title.trim() && !noteDraft.content_md.trim()) {
        saveStateLabel.value = "Draft";
        return;
      }
      const payload = {
        local_date: noteDraft.local_date || props.todayIso,
        title: noteDraft.title || null,
        content_md: noteDraft.content_md || "",
        mood: noteDraft.mood,
        energy: noteDraft.energy,
        tags: noteDraft.tags,
        linked_error_ids: noteDraft.linked_error_ids,
        attachments: noteDraft.attachments,
      };
      const uid = effectiveUserId();
      if (typeof navigator !== "undefined" && !navigator.onLine && uid && typeof localDb !== "undefined" && localDb.queueArenaAction) {
        await localDb.queueArenaAction(uid, "upsert_note", payload);
        saveStateLabel.value = "Saved offline (queued)";
        emit("outbox-changed");
        return;
      }
      saveStateLabel.value = "Saving...";
      try {
        let saved;
        if (noteDraft.id) {
          const res = await api.patch(`/api/arena/notes/${noteDraft.id}`, payload);
          saved = res.note;
        } else {
          const res = await api.post("/api/arena/notes", payload);
          saved = res.note;
          noteDraft.id = saved.id;
        }
        const idx = notes.value.findIndex((x) => x.id === saved.id);
        if (idx >= 0) notes.value[idx] = saved;
        else notes.value.unshift(saved);
        saveStateLabel.value = "Saved";
      } catch (err) {
        if (uid && typeof localDb !== "undefined" && localDb.queueArenaAction) {
          await localDb.queueArenaAction(uid, "upsert_note", payload);
          saveStateLabel.value = "Saved offline (queued)";
          emit("outbox-changed");
        } else {
          saveStateLabel.value = "Save failed";
          store.toast(err.message || "Could not save note", "danger");
        }
      }
    }

    async function deleteNote(n) {
      try {
        await api.del(`/api/arena/notes/${n.id}`);
        notes.value = notes.value.filter((x) => x.id !== n.id);
        if (noteDraft.id === n.id) startNewNote();
      } catch (e) {
        store.toast(e.message || "Could not delete note", "danger");
      }
    }

    function composeExportMarkdown() {
      const title = noteDraft.title || `Study Note (${noteDraft.local_date})`;
      const metaParts = [`Date: ${noteDraft.local_date}`];
      if (noteDraft.mood) metaParts.push(`Mood: ${noteDraft.mood}/5`);
      if (noteDraft.energy) metaParts.push(`Energy: ${energyText(noteDraft.energy)}`);
      if (noteDraft.tags.length) metaParts.push(`Tags: ${noteDraft.tags.map((t) => "#" + t).join(" ")}`);
      return `# ${title}\n\n_${metaParts.join(" | ")}_\n\n${noteDraft.content_md || ""}\n`;
    }

    async function sendToNotesPdf() {
      const uid = effectiveUserId();
      if (!uid || typeof localDb === "undefined" || !localDb.saveNotesDraft) {
        store.toast("Draft storage unavailable.", "warning");
        return;
      }
      await saveNoteNow();
      const title = noteDraft.title || `Arena Note ${noteDraft.local_date}`;
      const draftId = `arena_note_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`;
      try {
        await localDb.saveNotesDraft(uid, {
          draftId,
          name: title.slice(0, 120),
          content: composeExportMarkdown(),
          createdAt: Date.now(),
          updatedAt: Date.now(),
        });
        await localDb.setNotesPref(uid, "lastDraftId", draftId);
        router.push("/notes-pdf");
      } catch (e) {
        store.toast(e.message || "Could not create Notes -> PDF draft", "danger");
      }
    }

    function downloadNoteMarkdown() {
      const md = composeExportMarkdown();
      const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `arena-note-${noteDraft.local_date || "today"}.md`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 5000);
    }

    async function printNotePdf() {
      try {
        await Promise.all([
          EfVendor.ensureScript("/static/js/notes_pipeline.js"),
          EfVendor.ensureMarkdown(),
          EfVendor.ensureKatex(),
        ]);
        const NP = window.NotesPipeline || window.EfNotesPipeline;
        if (!NP) throw new Error("Print pipeline unavailable.");
        const md = composeExportMarkdown();
        const rendered = NP.renderMarkdownToCleanHtml(md, {
          marked: window.marked,
          DOMPurify: window.DOMPurify,
          katex: window.katex,
        });
        const docHtml = NP.buildPrintHtmlDocument({
          title: noteDraft.title || `Arena Note ${noteDraft.local_date}`,
          dateLabel: noteDraft.local_date,
          palette: "navy",
          density: "medium",
          contentHtml: rendered.html,
          origin: window.location.origin,
          includeInteractiveToolbar: false,
        });
        const iframe = document.createElement("iframe");
        iframe.setAttribute("title", "Arena Note Print Frame");
        iframe.style.position = "fixed";
        iframe.style.width = "0";
        iframe.style.height = "0";
        iframe.style.border = "0";
        iframe.style.opacity = "0";
        const cleanup = () => {
          if (iframe.parentNode) iframe.remove();
        };
        iframe.addEventListener("load", () => {
          const win = iframe.contentWindow;
          if (!win) { cleanup(); return; }
          win.addEventListener("afterprint", cleanup, { once: true });
          try {
            win.focus();
            win.print();
          } finally {
            setTimeout(cleanup, 60000);
          }
        });
        iframe.srcdoc = docHtml;
        document.body.appendChild(iframe);
      } catch (e) {
        store.toast(e.message || "Could not prepare print document", "danger");
      }
    }

    onMounted(async () => {
      const jobs = [];
      if (props.mode !== "notes") jobs.push(loadManifestData());
      if (props.mode !== "manifest") jobs.push(loadNotes());
      await Promise.all(jobs);
    });

    onUnmounted(() => {
      if (autosaveTimer) clearTimeout(autosaveTimer);
      closeSlideshow();
      if (speechRec && dictating.value) {
        try { speechRec.stop(); } catch (_) {}
      }
    });

    return {
      goals,
      goalFilter,
      goalFilters,
      goalStatuses,
      filteredGoals,
      goalDraft,
      goalCreateSheetOpen,
      selectedGoalId,
      selectedGoal,
      openGoalCreateSheet,
      openGoalDetail,
      doneMilestonesCount,
      daysLeftLabel,
      milestoneDrafts,
      goalProgressPct,
      metricLabel,
      addGoal,
      stepGoalValue,
      updateGoalStatus,
      deleteGoal,
      addMilestone,
      toggleMilestone,
      deleteMilestone,
      affirmations,
      activeAffirmations,
      displayedAffirmation,
      affIndex,
      affSheetOpen,
      affDraft,
      prevAffirmation,
      nextAffirmation,
      addAffirmation,
      toggleAffirmationPin,
      repeatAffirmation,
      deleteAffirmation,
      visionItems,
      visionDraft,
      visionSheetOpen,
      visionImageUrls,
      onVisionFilesSelected,
      addVisionItem,
      deleteVisionItem,
      showSlideshow,
      slideshowItems,
      currentSlide,
      slideshowPaused,
      slideshowDuration,
      slideshowRemainingSec,
      breatheLabel,
      formatTimer,
      openSlideshow,
      setSlideshowDuration,
      prevSlide,
      nextSlide,
      closeSlideshow,
      notes,
      noteVisibleLimit,
      visibleNotes,
      onThisDay,
      noteSearch,
      noteTagFilter,
      noteDateFilter,
      notesFilterSheetOpen,
      activeNotesFilterCount,
      composerExpanded,
      isComposerOpen,
      weeklyNoteStats,
      saveStateLabel,
      noteDraft,
      noteTagsText,
      noteTextareaRef,
      noteAttachmentUrls,
      availableErrors,
      quickEmojis,
      moodOptions,
      energySteps,
      energyStepActive,
      moodFace,
      energyText,
      previewCacheKey,
      speechSupported,
      dictating,
      loadNotes,
      selectNote,
      startNewNote,
      scheduleNoteAutosave,
      onTagsTextChanged,
      setMood,
      setEnergy,
      applyPromptTemplate,
      applyToolbarFormat,
      insertMarkdownSnippet,
      ensureErrorsLoaded,
      linkSelectedError,
      unlinkError,
      onNotePhotoFiles,
      removeAttachment,
      toggleDictation,
      saveNoteNow,
      deleteNote,
      sendToNotesPdf,
      downloadNoteMarkdown,
      printNotePdf,
    };
  },
};
if (typeof window !== "undefined") window.ArenaManifestTab = ArenaManifestTab;
