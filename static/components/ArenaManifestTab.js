/* My Arena — Part 4: Manifestation (Goals, Milestones, Affirmations, Vision Board & Slideshow) + Daily Quick Note Box */

const ArenaManifestTab = {
  props: {
    userId: { type: [Number, String], default: null },
    todayIso: { type: String, required: true },
    selectedDate: { type: String, required: true },
  },
  emits: ["affirmation-updated", "outbox-changed"],
  template: `
    <div id="arenaManifestTab">
      <!-- MANIFESTATION SUITE -->
      <section aria-label="Manifestation suite" class="mb-4">
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
          <div>
            <h2 class="h5 fw-bold mb-0"><i class="bi bi-stars text-primary me-2" aria-hidden="true"></i>Manifestation &amp; Goals</h2>
            <p class="small text-muted mb-0">Clear intentions, measurable targets synced to your real practice, and calm daily visualization.</p>
          </div>
          <div class="d-flex flex-wrap gap-2">
            <button type="button" class="btn btn-outline-primary btn-sm" @click="openSlideshow" :disabled="!slideshowItems.length">
              <i class="bi bi-play-circle me-1" aria-hidden="true"></i>Visualize Slideshow
            </button>
          </div>
        </div>

        <div class="row g-3">
          <!-- GOALS & MILESTONES -->
          <div class="col-12 col-xl-7">
            <div class="ef-card p-3 h-100">
              <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2">
                <h3 class="h6 fw-bold mb-0">Goals &amp; Milestones</h3>
                <div class="btn-group btn-group-sm" role="group" aria-label="Filter goals">
                  <button
                    v-for="gf in goalFilters"
                    :key="gf.id"
                    type="button"
                    class="btn"
                    :class="goalFilter === gf.id ? 'btn-primary' : 'btn-outline-secondary'"
                    @click="goalFilter = gf.id"
                  >{{ gf.label }}</button>
                </div>
              </div>

              <!-- Add Goal Form -->
              <form @submit.prevent="addGoal" class="border rounded p-2 mb-3 bg-body-tertiary">
                <div class="row g-2 align-items-end">
                  <div class="col-12 col-md-5">
                    <label for="arenaGoalTitle" class="form-label small fw-semibold mb-1">Goal title</label>
                    <input id="arenaGoalTitle" v-model.trim="goalDraft.title" type="text" class="form-control form-control-sm" maxlength="220" placeholder="e.g., Reach 80% accuracy in Algorithms" required />
                  </div>
                  <div class="col-6 col-md-3">
                    <label for="arenaGoalMetric" class="form-label small fw-semibold mb-1">Auto metric</label>
                    <select id="arenaGoalMetric" v-model="goalDraft.metric_type" class="form-select form-select-sm">
                      <option value="manual">Manual target</option>
                      <option value="tests_completed">Tests completed</option>
                      <option value="questions_solved">Questions solved</option>
                      <option value="study_hours">Study hours</option>
                      <option value="accuracy_pct">Accuracy %</option>
                    </select>
                  </div>
                  <div class="col-3 col-md-2">
                    <label for="arenaGoalTarget" class="form-label small fw-semibold mb-1">Target</label>
                    <input id="arenaGoalTarget" v-model.number="goalDraft.target_value" type="number" min="1" max="100000" step="0.5" class="form-control form-control-sm" />
                  </div>
                  <div class="col-3 col-md-2 d-grid">
                    <button type="submit" class="btn btn-primary btn-sm">Add Goal</button>
                  </div>
                  <div class="col-12 col-md-8">
                    <label for="arenaGoalWhy" class="form-label small mb-1 visually-hidden">Why this matters</label>
                    <input id="arenaGoalWhy" v-model.trim="goalDraft.why" type="text" class="form-control form-control-sm" maxlength="300" placeholder="Why this matters to you (optional)" />
                  </div>
                  <div class="col-12 col-md-4">
                    <label for="arenaGoalDate" class="form-label small mb-1 visually-hidden">Target date</label>
                    <input id="arenaGoalDate" v-model="goalDraft.target_date" type="date" class="form-control form-control-sm" aria-label="Target date" />
                  </div>
                </div>
              </form>

              <div v-if="filteredGoals.length === 0" class="text-muted small py-3 text-center border rounded">
                No goals in this view yet. Add a clear target above.
              </div>

              <div v-else class="d-flex flex-column gap-2">
                <div v-for="g in filteredGoals" :key="g.id" class="border rounded p-2">
                  <div class="d-flex flex-wrap justify-content-between align-items-start gap-2">
                    <div>
                      <div class="fw-semibold">{{ g.title }}</div>
                      <div v-if="g.why" class="small text-muted">{{ g.why }}</div>
                      <div class="d-flex flex-wrap align-items-center gap-2 mt-1 small text-muted">
                        <span class="badge bg-info-subtle text-body">{{ metricLabel(g.metric_type) }}</span>
                        <span v-if="g.target_date"><i class="bi bi-calendar-event me-1" aria-hidden="true"></i>{{ g.target_date }}</span>
                        <span class="ef-mono">{{ g.effective_value ?? g.current_value }}/{{ g.target_value }} ({{ goalProgressPct(g) }}%)</span>
                      </div>
                    </div>
                    <div class="d-flex flex-wrap align-items-center gap-1">
                      <button
                        v-if="g.metric_type === 'manual'"
                        type="button"
                        class="btn btn-outline-secondary btn-sm py-0 px-2"
                        @click="stepGoalValue(g, 1)"
                        :aria-label="'+1 increment ' + g.title"
                      >+1</button>
                      <select
                        class="form-select form-select-sm"
                        style="width: auto;"
                        :value="g.status"
                        :aria-label="'Status for ' + g.title"
                        @change="updateGoalStatus(g, $event.target.value)"
                      >
                        <option value="active">Active</option>
                        <option value="achieved">Achieved</option>
                        <option value="parked">Parked</option>
                      </select>
                      <button
                        type="button"
                        class="btn btn-outline-danger btn-sm py-0 px-2"
                        @click="deleteGoal(g)"
                        :aria-label="'Delete goal ' + g.title"
                      ><i class="bi bi-trash" aria-hidden="true"></i></button>
                    </div>
                  </div>
                  <div class="progress my-2" style="height: 6px;" role="progressbar" :aria-valuenow="goalProgressPct(g)" aria-valuemin="0" aria-valuemax="100" :aria-label="'Progress for ' + g.title">
                    <div class="progress-bar" :class="g.status === 'achieved' ? 'bg-success' : 'bg-primary'" :style="{ width: goalProgressPct(g) + '%' }"></div>
                  </div>

                  <!-- Milestones -->
                  <div class="ps-2 border-start">
                    <div v-for="m in (g.milestones || [])" :key="m.id" class="d-flex align-items-center justify-content-between gap-2 py-1 small">
                      <label class="d-flex align-items-center gap-2 mb-0" style="cursor: pointer;">
                        <input type="checkbox" class="form-check-input mt-0" :checked="m.done" @change="toggleMilestone(m)" />
                        <span :class="{ 'text-decoration-line-through text-muted': m.done }">{{ m.title }}</span>
                      </label>
                      <button type="button" class="btn btn-link btn-sm text-danger p-0" @click="deleteMilestone(m)" :aria-label="'Delete milestone ' + m.title">
                        <i class="bi bi-x-lg" aria-hidden="true"></i>
                      </button>
                    </div>
                    <form @submit.prevent="addMilestone(g)" class="d-flex gap-1 mt-1">
                      <input
                        v-model.trim="milestoneDrafts[g.id]"
                        type="text"
                        class="form-control form-control-sm"
                        maxlength="200"
                        placeholder="Add milestone step..."
                        :aria-label="'Add milestone for ' + g.title"
                      />
                      <button type="submit" class="btn btn-outline-secondary btn-sm text-nowrap">Add Step</button>
                    </form>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- AFFIRMATIONS + VISION BOARD -->
          <div class="col-12 col-xl-5 d-flex flex-column gap-3">
            <!-- Affirmations -->
            <div class="ef-card p-3">
              <div class="d-flex justify-content-between align-items-center mb-2">
                <h3 class="h6 fw-bold mb-0">Daily Affirmations</h3>
                <span class="badge bg-secondary-subtle text-body">{{ affirmations.length }} saved</span>
              </div>
              <form @submit.prevent="addAffirmation" class="row g-2 mb-3">
                <div class="col-12 col-sm-9">
                  <label for="arenaAffInput" class="visually-hidden">New affirmation</label>
                  <input id="arenaAffInput" v-model.trim="affDraft.text" type="text" class="form-control form-control-sm" maxlength="280" placeholder="e.g., I verify edge cases calmly under exam pressure." required />
                </div>
                <div class="col-12 col-sm-3 d-grid">
                  <button type="submit" class="btn btn-primary btn-sm">Save</button>
                </div>
              </form>

              <div v-if="affirmations.length === 0" class="text-muted small py-2 text-center border rounded">
                Add an affirmation to anchor your study mindset.
              </div>
              <div v-else class="d-flex flex-column gap-2" style="max-height: 260px; overflow-y: auto;">
                <div v-for="a in affirmations" :key="a.id" class="border rounded p-2 d-flex flex-column gap-1">
                  <div class="d-flex justify-content-between align-items-start gap-2">
                    <span class="small fw-medium">{{ a.text }}</span>
                    <div class="d-flex gap-1 flex-shrink-0">
                      <button
                        type="button"
                        class="btn btn-sm py-0 px-1"
                        :class="a.pinned ? 'btn-warning' : 'btn-outline-secondary'"
                        @click="toggleAffirmationPin(a)"
                        :aria-label="(a.pinned ? 'Unpin ' : 'Pin ') + a.text"
                      ><i class="bi bi-pin-angle" aria-hidden="true"></i></button>
                      <button
                        type="button"
                        class="btn btn-outline-danger btn-sm py-0 px-1"
                        @click="deleteAffirmation(a)"
                        :aria-label="'Delete affirmation ' + a.text"
                      ><i class="bi bi-trash" aria-hidden="true"></i></button>
                    </div>
                  </div>
                  <div class="d-flex justify-content-between align-items-center small">
                    <span class="badge bg-secondary-subtle text-body">{{ a.repeat_count || 0 }} repeats</span>
                    <button type="button" class="btn btn-outline-primary btn-sm py-0 px-2" @click="repeatAffirmation(a)">
                      <i class="bi bi-heart-fill me-1" aria-hidden="true"></i>Repeat Today ({{ a.today_count || 0 }})
                    </button>
                  </div>
                </div>
              </div>
            </div>

            <!-- Vision Board -->
            <div class="ef-card p-3">
              <div class="d-flex justify-content-between align-items-center mb-2">
                <h3 class="h6 fw-bold mb-0">Vision Board</h3>
                <span class="small text-muted">Photos stored privately on this device</span>
              </div>
              <form @submit.prevent="addVisionItem" class="row g-2 mb-3">
                <div class="col-12 col-sm-6">
                  <label for="arenaVisionTitle" class="visually-hidden">Vision title</label>
                  <input id="arenaVisionTitle" v-model.trim="visionDraft.title" type="text" class="form-control form-control-sm" maxlength="160" placeholder="Target milestone / dream rank" required />
                </div>
                <div class="col-12 col-sm-6">
                  <label for="arenaVisionCaption" class="visually-hidden">Vision caption</label>
                  <input id="arenaVisionCaption" v-model.trim="visionDraft.caption" type="text" class="form-control form-control-sm" maxlength="280" placeholder="Short cue or date..." />
                </div>
                <div class="col-8">
                  <label for="arenaVisionFile" class="visually-hidden">Optional local photo</label>
                  <input id="arenaVisionFile" ref="visionFileInput" type="file" accept="image/*" class="form-control form-control-sm" @change="onVisionFileSelected" />
                </div>
                <div class="col-4 d-grid">
                  <button type="submit" class="btn btn-primary btn-sm">Add Card</button>
                </div>
              </form>

              <div v-if="visionItems.length === 0" class="text-muted small py-2 text-center border rounded">
                Add vision cards and launch Visualize Slideshow for a calm pre-study reset.
              </div>
              <div v-else class="row g-2">
                <div v-for="v in visionItems" :key="v.id" class="col-6">
                  <div class="border rounded p-2 h-100 d-flex flex-column justify-content-between">
                    <div>
                      <img v-if="visionImageUrls[v.id]" :src="visionImageUrls[v.id]" :alt="v.title" class="w-100 rounded mb-1" style="max-height: 92px; object-fit: cover;" />
                      <div class="fw-semibold small">{{ v.title }}</div>
                      <div v-if="v.caption" class="small text-muted">{{ v.caption }}</div>
                    </div>
                    <div class="text-end mt-1">
                      <button type="button" class="btn btn-outline-danger btn-sm py-0 px-1" @click="deleteVisionItem(v)" :aria-label="'Delete vision card ' + v.title">
                        <i class="bi bi-trash" aria-hidden="true"></i>
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- DAILY QUICK NOTE BOX -->
      <section aria-label="Daily Quick Note Box">
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2">
          <div>
            <h2 class="h5 fw-bold mb-0"><i class="bi bi-journal-text text-primary me-2" aria-hidden="true"></i>Daily Quick Note</h2>
            <p class="small text-muted mb-0">Markdown &amp; LaTeX reflection journal with Error Notebook links, voice dictation, and 1s autosave.</p>
          </div>
          <div class="d-flex flex-wrap align-items-center gap-2">
            <span class="badge bg-secondary-subtle text-body">{{ saveStateLabel }}</span>
            <button type="button" class="btn btn-outline-primary btn-sm" @click="startNewNote">
              <i class="bi bi-plus-lg me-1" aria-hidden="true"></i>New Note
            </button>
          </div>
        </div>

        <div class="row g-3">
          <!-- Left: Filters, On This Day, Notes History -->
          <div class="col-12 col-lg-4 d-flex flex-column gap-3">
            <div class="ef-card p-3">
              <div class="row g-2 mb-2">
                <div class="col-6">
                  <label for="arenaNoteSearch" class="form-label small fw-semibold mb-1">Search notes</label>
                  <input id="arenaNoteSearch" v-model.trim="noteSearch" type="search" class="form-control form-control-sm" placeholder="Search title or body..." @keyup.enter="loadNotes" />
                </div>
                <div class="col-6">
                  <label for="arenaNoteTagFilter" class="form-label small fw-semibold mb-1">Tag filter</label>
                  <input id="arenaNoteTagFilter" v-model.trim="noteTagFilter" type="text" class="form-control form-control-sm" placeholder="e.g., mock, dp" @keyup.enter="loadNotes" />
                </div>
                <div class="col-8">
                  <label for="arenaNoteDateFilter" class="form-label small fw-semibold mb-1">Filter date (optional)</label>
                  <input id="arenaNoteDateFilter" v-model="noteDateFilter" type="date" class="form-control form-control-sm" />
                </div>
                <div class="col-4 d-flex align-items-end gap-1">
                  <button type="button" class="btn btn-primary btn-sm w-100" @click="loadNotes">Go</button>
                </div>
              </div>

              <!-- Weekly Reflection Summary -->
              <div class="p-2 rounded border bg-body-tertiary small mb-2">
                <div class="fw-semibold mb-1">Journal Summary ({{ notes.length }} entries)</div>
                <div class="d-flex justify-content-between text-muted">
                  <span>Avg Mood: <strong class="text-body">{{ weeklyNoteStats.avgMood }}</strong></span>
                  <span>Avg Energy: <strong class="text-body">{{ weeklyNoteStats.avgEnergy }}</strong></span>
                </div>
              </div>

              <!-- On This Day memories -->
              <div v-if="onThisDay.length > 0" class="p-2 rounded border border-info bg-info-subtle small mb-2">
                <div class="fw-bold mb-1"><i class="bi bi-clock-history me-1" aria-hidden="true"></i>On This Day</div>
                <button
                  v-for="mem in onThisDay"
                  :key="'mem-' + mem.id"
                  type="button"
                  class="btn btn-sm btn-link text-body text-start p-0 d-block text-decoration-none"
                  @click="selectNote(mem)"
                >{{ mem.local_date }} — {{ mem.title || 'Untitled Note' }}</button>
              </div>

              <!-- Notes list -->
              <div v-if="notes.length === 0" class="text-muted small py-3 text-center">No notes match this filter yet.</div>
              <div v-else class="d-flex flex-column gap-2" style="max-height: 440px; overflow-y: auto;">
                <div
                  v-for="n in visibleNotes"
                  :key="n.id"
                  class="border rounded p-2"
                  :class="noteDraft.id === n.id ? 'border-primary border-2' : ''"
                >
                  <div class="d-flex justify-content-between align-items-start gap-2">
                    <button type="button" class="btn btn-link text-body text-start p-0 text-decoration-none fw-semibold flex-grow-1" @click="selectNote(n)">
                      {{ n.title || 'Untitled Reflection' }}
                    </button>
                    <button type="button" class="btn btn-outline-danger btn-sm py-0 px-1" @click="deleteNote(n)" :aria-label="'Delete note ' + (n.title || n.local_date)">
                      <i class="bi bi-trash" aria-hidden="true"></i>
                    </button>
                  </div>
                  <div class="small text-muted d-flex flex-wrap gap-2 mt-1">
                    <span>{{ n.local_date }}</span>
                    <span v-if="n.mood">Mood {{ n.mood }}/5</span>
                    <span v-if="n.energy">Energy {{ n.energy }}/5</span>
                  </div>
                  <div v-if="(n.tags || []).length" class="d-flex flex-wrap gap-1 mt-1">
                    <span v-for="tg in n.tags" :key="tg" class="badge bg-secondary-subtle text-body">#{{ tg }}</span>
                  </div>
                </div>
                <div v-if="notes.length > noteVisibleLimit" class="text-center pt-1">
                  <button type="button" class="btn btn-outline-secondary btn-sm" @click="noteVisibleLimit += 30">
                    Show more notes ({{ notes.length - noteVisibleLimit }} remaining)
                  </button>
                </div>
              </div>
            </div>
          </div>

          <!-- Right: Composer + Live <ef-rich> Preview -->
          <div class="col-12 col-lg-8">
            <div class="ef-card p-3">
              <div class="row g-2 mb-2">
                <div class="col-12 col-md-8">
                  <label for="arenaQuickNoteTitle" class="form-label small fw-semibold mb-1">Note title</label>
                  <input id="arenaQuickNoteTitle" v-model="noteDraft.title" type="text" class="form-control form-control-sm" maxlength="200" placeholder="Daily reflection, revision takeaways, or error post-mortem" @input="scheduleNoteAutosave" />
                </div>
                <div class="col-12 col-md-4">
                  <label for="arenaQuickNoteDate" class="form-label small fw-semibold mb-1">Date</label>
                  <input id="arenaQuickNoteDate" v-model="noteDraft.local_date" type="date" class="form-control form-control-sm" @change="scheduleNoteAutosave" />
                </div>
              </div>

              <!-- Mood & Energy + Prompt Templates -->
              <div class="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-2">
                <div class="d-flex flex-wrap align-items-center gap-3">
                  <div class="d-flex align-items-center gap-1" role="group" aria-label="Mood rating 1 to 5">
                    <span class="small fw-semibold me-1">Mood:</span>
                    <button
                      v-for="m in [1,2,3,4,5]"
                      :key="'mood-' + m"
                      type="button"
                      class="btn btn-sm py-0 px-2"
                      :class="noteDraft.mood === m ? 'btn-primary' : 'btn-outline-secondary'"
                      :aria-pressed="noteDraft.mood === m ? 'true' : 'false'"
                      :aria-label="'Mood ' + m + ' out of 5'"
                      @click="setMood(m)"
                    >{{ m }}</button>
                  </div>
                  <div class="d-flex align-items-center gap-1" role="group" aria-label="Energy rating 1 to 5">
                    <span class="small fw-semibold me-1">Energy:</span>
                    <button
                      v-for="e in [1,2,3,4,5]"
                      :key="'energy-' + e"
                      type="button"
                      class="btn btn-sm py-0 px-2"
                      :class="noteDraft.energy === e ? 'btn-success' : 'btn-outline-secondary'"
                      :aria-pressed="noteDraft.energy === e ? 'true' : 'false'"
                      :aria-label="'Energy ' + e + ' out of 5'"
                      @click="setEnergy(e)"
                    >{{ e }}</button>
                  </div>
                </div>
                <div class="d-flex flex-wrap gap-1">
                  <button type="button" class="btn btn-outline-secondary btn-sm py-0 px-2" @click="applyPromptTemplate('morning')">Morning Intention</button>
                  <button type="button" class="btn btn-outline-secondary btn-sm py-0 px-2" @click="applyPromptTemplate('mock')">Post-Mock Review</button>
                  <button type="button" class="btn btn-outline-secondary btn-sm py-0 px-2" @click="applyPromptTemplate('evening')">Evening Shutdown</button>
                </div>
              </div>

              <!-- Mini Markdown & Emoji Toolbar -->
              <div class="d-flex flex-wrap align-items-center gap-1 p-2 rounded border bg-body-tertiary mb-2">
                <button type="button" class="btn btn-outline-secondary btn-sm py-0 px-2" @click="applyToolbarFormat('bold')" aria-label="B bold text"><strong>B</strong></button>
                <button type="button" class="btn btn-outline-secondary btn-sm py-0 px-2" @click="applyToolbarFormat('italic')" aria-label="I italic text"><em>I</em></button>
                <button type="button" class="btn btn-outline-secondary btn-sm py-0 px-2" @click="applyToolbarFormat('code')" aria-label="Code inline snippet">Code</button>
                <button type="button" class="btn btn-outline-secondary btn-sm py-0 px-2" @click="applyToolbarFormat('math')" aria-label="$x$ inline math">$x$</button>
                <button type="button" class="btn btn-outline-secondary btn-sm py-0 px-2" @click="applyToolbarFormat('list')" aria-label="List bullet item">List</button>
                <span class="vr mx-1"></span>
                <button
                  v-for="em in quickEmojis"
                  :key="em"
                  type="button"
                  class="btn btn-outline-secondary btn-sm py-0 px-1"
                  @click="insertMarkdownSnippet(em + ' ', '')"
                  :aria-label="'Insert emoji ' + em"
                >{{ em }}</button>
                <span v-if="speechSupported" class="vr mx-1"></span>
                <button
                  v-if="speechSupported"
                  type="button"
                  class="btn btn-sm py-0 px-2"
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
                rows="6"
                maxlength="20000"
                class="form-control ef-mono small mb-2"
                placeholder="Write Markdown notes, $$E = mc^2$$ formulas, or checklists..."
                @input="scheduleNoteAutosave"
              ></textarea>

              <!-- Tags + Linked Errors + Local Photo Attachment -->
              <div class="row g-2 mb-2">
                <div class="col-12 col-md-5">
                  <label for="arenaNoteTagsInput" class="form-label small fw-semibold mb-1">Tags (comma separated)</label>
                  <input id="arenaNoteTagsInput" v-model="noteTagsText" type="text" class="form-control form-control-sm" placeholder="revision, graphs, mock-1" @input="onTagsTextChanged" />
                </div>
                <div class="col-12 col-md-4">
                  <label for="arenaErrorLinkSelect" class="form-label small fw-semibold mb-1">Link Error Notebook item</label>
                  <select id="arenaErrorLinkSelect" class="form-select form-select-sm" @focus="ensureErrorsLoaded" @change="linkSelectedError($event)">
                    <option value="">Select error to link...</option>
                    <option v-for="err in availableErrors" :key="err.id" :value="err.id">#{{ err.id }} — {{ err.subject || err.exam_type }} ({{ err.status }})</option>
                  </select>
                </div>
                <div class="col-12 col-md-3">
                  <label for="arenaNotePhotoInput" class="form-label small fw-semibold mb-1">Attach photo</label>
                  <input id="arenaNotePhotoInput" type="file" accept="image/*" class="form-control form-control-sm" @change="attachNotePhoto" />
                </div>
              </div>

              <!-- Linked Errors & Attached Images Chips -->
              <div v-if="noteDraft.linked_error_ids.length || noteDraft.attachments.length" class="d-flex flex-wrap gap-2 mb-2">
                <span v-for="eid in noteDraft.linked_error_ids" :key="'el-' + eid" class="badge bg-warning-subtle text-body d-inline-flex align-items-center gap-1">
                  Error #{{ eid }}
                  <button type="button" class="btn-close" style="font-size: 0.6rem;" :aria-label="'Unlink error ' + eid" @click="unlinkError(eid)"></button>
                </span>
                <div v-for="att in noteDraft.attachments" :key="att.asset_key" class="border rounded p-1 d-inline-flex align-items-center gap-2 small">
                  <img v-if="noteAttachmentUrls[att.asset_key]" :src="noteAttachmentUrls[att.asset_key]" :alt="att.name || 'Attached study photo'" style="height: 36px; width: 36px; object-fit: cover;" class="rounded" />
                  <span>{{ att.name || 'Attachment' }}</span>
                  <button type="button" class="btn btn-link btn-sm text-danger p-0" :aria-label="'Remove attachment ' + (att.name || att.asset_key)" @click="removeAttachment(att.asset_key)">
                    <i class="bi bi-x" aria-hidden="true"></i>
                  </button>
                </div>
              </div>

              <!-- Actions Bar -->
              <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 border-top pt-2 mb-3">
                <div class="d-flex flex-wrap gap-2">
                  <button type="button" class="btn btn-primary btn-sm" @click="saveNoteNow">
                    <i class="bi bi-save me-1" aria-hidden="true"></i>Save Note
                  </button>
                  <button type="button" class="btn btn-outline-primary btn-sm" @click="sendToNotesPdf">
                    <i class="bi bi-file-earmark-pdf me-1" aria-hidden="true"></i>Send to Notes -&gt; PDF
                  </button>
                </div>
                <div class="d-flex flex-wrap gap-2">
                  <button type="button" class="btn btn-outline-secondary btn-sm" @click="downloadNoteMarkdown">
                    <i class="bi bi-download me-1" aria-hidden="true"></i>.md
                  </button>
                  <button type="button" class="btn btn-outline-secondary btn-sm" @click="printNotePdf">
                    <i class="bi bi-printer me-1" aria-hidden="true"></i>Print PDF
                  </button>
                </div>
              </div>

              <!-- Live Sanitized Preview via <ef-rich> -->
              <div class="border rounded p-3 bg-body-tertiary">
                <div class="small fw-semibold text-muted mb-2">Live Preview (sanitized Markdown &amp; KaTeX)</div>
                <ef-rich v-if="noteDraft.content_md" :content="noteDraft.content_md" content-format="md" :question-id="previewCacheKey" scope="arena_note" />
                <div v-else class="small text-muted">Start writing above to see live formatted Markdown and math here.</div>
              </div>
            </div>
          </div>
        </div>
      </section>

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
                  <div class="small text-muted">Session timer</div>
                  <div class="h4 ef-mono mb-0">{{ formatTimer(slideshowRemainingSec) }}</div>
                  <div class="btn-group btn-group-sm mt-1" role="group" aria-label="Slideshow duration">
                    <button type="button" class="btn" :class="slideshowDuration === 60 ? 'btn-primary' : 'btn-outline-secondary'" @click="setSlideshowDuration(60)">1m</button>
                    <button type="button" class="btn" :class="slideshowDuration === 120 ? 'btn-primary' : 'btn-outline-secondary'" @click="setSlideshowDuration(120)">2m</button>
                    <button type="button" class="btn" :class="slideshowDuration === 300 ? 'btn-primary' : 'btn-outline-secondary'" @click="setSlideshowDuration(300)">5m</button>
                  </div>
                </div>
              </div>

              <div v-if="currentSlide" class="p-4 border rounded bg-body-tertiary">
                <img v-if="currentSlide.imageUrl" :src="currentSlide.imageUrl" :alt="currentSlide.title" class="rounded mb-3" style="max-height: 220px; max-width: 100%; object-fit: contain;" />
                <div class="badge bg-primary-subtle text-body mb-2">{{ currentSlide.kind }}</div>
                <h3 class="h4 fw-bold mb-1">{{ currentSlide.title }}</h3>
                <p v-if="currentSlide.caption" class="text-muted mb-0">{{ currentSlide.caption }}</p>
              </div>
            </div>
            <div class="modal-footer justify-content-between">
              <div class="d-flex gap-2">
                <button type="button" class="btn btn-outline-secondary btn-sm" @click="prevSlide">Previous</button>
                <button type="button" class="btn btn-outline-secondary btn-sm" @click="nextSlide">Next</button>
                <button type="button" class="btn btn-outline-primary btn-sm" @click="slideshowPaused = !slideshowPaused">{{ slideshowPaused ? 'Resume' : 'Pause' }}</button>
              </div>
              <button type="button" class="btn btn-primary btn-sm" @click="closeSlideshow">Done</button>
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

    const visionItems = ref([]);
    const visionDraft = reactive({ title: "", caption: "", pendingFile: null });
    const visionFileInput = ref(null);
    const visionImageUrls = reactive({});

    // Slideshow state
    const showSlideshow = ref(false);
    const slideshowPaused = ref(false);
    const slideshowDuration = ref(120);
    const slideshowRemainingSec = ref(120);
    const slideIdx = ref(0);
    const breatheTick = ref(0);
    let slideshowIv = null;

    // Quick Note state
    const notes = ref([]);
    const onThisDay = ref([]);
    const noteSearch = ref("");
    const noteTagFilter = ref("");
    const noteDateFilter = ref("");
    const availableErrors = ref([]);
    let errorsLoaded = false;
    const saveStateLabel = ref("Saved");
    const noteTextareaRef = ref(null);
    const noteAttachmentUrls = reactive({});
    const noteVisibleLimit = ref(30);
    const visibleNotes = computed(() => notes.value.slice(0, noteVisibleLimit.value));
    const quickEmojis = ["🔥", "💡", "✅", "🧠", "💪"];

    const noteDraft = reactive({
      id: null,
      local_date: props.selectedDate || props.todayIso,
      title: "",
      content_md: "",
      mood: 4,
      energy: 4,
      tags: [],
      linked_error_ids: [],
      attachments: [],
    });
    const noteTagsText = ref("");
    let autosaveTimer = null;

    // Speech recognition (only exposed when supported)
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

    function metricLabel(mt) {
      const map = {
        manual: "Manual",
        tests_completed: "Auto: Tests",
        questions_solved: "Auto: Questions",
        study_hours: "Auto: Study hrs",
        accuracy_pct: "Auto: Accuracy %",
      };
      return map[mt] || mt;
    }

    function formatTimer(sec) {
      const s = Math.max(0, Number(sec || 0));
      const m = Math.floor(s / 60);
      const r = s % 60;
      return `${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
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

    async function addAffirmation() {
      if (!affDraft.text) return;
      try {
        const res = await api.post("/api/arena/affirmations", {
          text: affDraft.text,
          category: affDraft.category,
        });
        affirmations.value.unshift(res.affirmation);
        affDraft.text = "";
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

    function onVisionFileSelected(ev) {
      const f = ev.target?.files?.[0] || null;
      visionDraft.pendingFile = f;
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
        if (visionFileInput.value) visionFileInput.value.value = "";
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

    // Daily Quick Note methods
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
      noteDraft.id = n.id;
      noteDraft.local_date = n.local_date || props.todayIso;
      noteDraft.title = n.title || "";
      noteDraft.content_md = n.content_md || "";
      noteDraft.mood = n.mood ?? 4;
      noteDraft.energy = n.energy ?? 4;
      noteDraft.tags = Array.isArray(n.tags) ? n.tags.slice() : [];
      noteDraft.linked_error_ids = Array.isArray(n.linked_error_ids) ? n.linked_error_ids.slice() : [];
      noteDraft.attachments = Array.isArray(n.attachments) ? n.attachments.slice() : [];
      noteTagsText.value = noteDraft.tags.join(", ");
      saveStateLabel.value = "Loaded";
      hydrateAttachmentUrls(noteDraft.attachments);
    }

    function startNewNote() {
      if (autosaveTimer) clearTimeout(autosaveTimer);
      noteDraft.id = null;
      noteDraft.local_date = props.selectedDate || props.todayIso;
      noteDraft.title = "";
      noteDraft.content_md = "";
      noteDraft.mood = 4;
      noteDraft.energy = 4;
      noteDraft.tags = [];
      noteDraft.linked_error_ids = [];
      noteDraft.attachments = [];
      noteTagsText.value = "";
      saveStateLabel.value = "Draft";
    }

    function scheduleNoteAutosave() {
      saveStateLabel.value = "Unsaved changes...";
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

    async function attachNotePhoto(ev) {
      const file = ev.target?.files?.[0];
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
      } finally {
        ev.target.value = "";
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
        speechRec.onend = () => {
          dictating.value = false;
        };
        speechRec.onerror = () => {
          dictating.value = false;
        };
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
      if (noteDraft.energy) metaParts.push(`Energy: ${noteDraft.energy}/5`);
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
          if (!win) {
            cleanup();
            return;
          }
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
      await Promise.all([loadManifestData(), loadNotes()]);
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
      filteredGoals,
      goalDraft,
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
      affDraft,
      addAffirmation,
      toggleAffirmationPin,
      repeatAffirmation,
      deleteAffirmation,
      visionItems,
      visionDraft,
      visionFileInput,
      visionImageUrls,
      onVisionFileSelected,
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
      weeklyNoteStats,
      saveStateLabel,
      noteDraft,
      noteTagsText,
      noteTextareaRef,
      noteAttachmentUrls,
      availableErrors,
      quickEmojis,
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
      attachNotePhoto,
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

