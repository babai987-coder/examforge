/* Listen Studio View (#/listen) — Markdown & Text-to-Speech Reader with Study Voices & Voice Lab */

const ListenView = {
  template: `
    <div id="listenRoot" class="pb-5">
      <ef-page-header
        title="Listen"
        description="Turn your Markdown notes, speeches, and daily takeaways into natural spoken study audio right on your device."
        help-tip="Paste or upload notes, pick Female or Male Study Voice, tap any sentence to start there, or press Space to Play/Pause."
      >
        <template #actions>
          <div class="d-flex flex-wrap gap-2">
            <button type="button" id="listenFormatterBtn" class="btn btn-outline-secondary btn-sm ef-touch-target" @click="formatterSheetOpen = true">
              <i class="bi bi-magic me-1" aria-hidden="true"></i>AI Formatter
            </button>
            <button type="button" id="listenVoiceLabBtn" class="btn btn-outline-secondary btn-sm ef-touch-target" @click="voiceLabOpen = true">
              <i class="bi bi-sliders2 me-1" aria-hidden="true"></i>Advanced: all device voices
            </button>
            <button type="button" id="listenDictBtn" class="btn btn-outline-secondary btn-sm ef-touch-target" @click="dictSheetOpen = true">
              <i class="bi bi-book me-1" aria-hidden="true"></i>Pronunciation ({{ pronunciationDict.length }})
            </button>
          </div>
        </template>
      </ef-page-header>

      <!-- Live status announcements for screen readers -->
      <div class="visually-hidden" aria-live="polite" id="listenLiveStatus">{{ liveAnnouncement }}</div>

      <div class="row g-3">
        <!-- LEFT / MAIN COLUMN: Input Card + Reader + Spoken Preview -->
        <div class="col-12 col-lg-7 d-flex flex-column gap-3">
          <!-- Input Source Card -->
          <section class="ef-card" aria-label="Text source">
            <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
              <div class="ef-segmented" role="tablist" aria-label="Choose text source">
                <button
                  v-for="tb in inputTabs"
                  :key="tb.id"
                  type="button"
                  role="tab"
                  class="ef-seg-btn"
                  :class="{ 'is-active': activeInputTab === tb.id }"
                  :aria-selected="activeInputTab === tb.id ? 'true' : 'false'"
                  @click="activeInputTab = tb.id"
                >{{ tb.label }}</button>
              </div>
              <div class="d-flex align-items-center gap-2">
                <label for="listenLangSelect" class="small fw-semibold mb-0">Language</label>
                <select id="listenLangSelect" class="form-select form-select-sm" style="width: auto;" v-model="langMode" @change="persistPrefs">
                  <option value="auto">Auto-detect</option>
                  <option value="en-IN">English (India)</option>
                  <option value="en-GB">English (UK)</option>
                  <option value="en-US">English (US)</option>
                  <option value="hi-IN">Hindi (hi-IN)</option>
                  <option value="te-IN">Telugu (te-IN)</option>
                  <option value="ta-IN">Tamil (ta-IN)</option>
                  <option value="bn-IN">Bengali (bn-IN)</option>
                </select>
                <button type="button" id="listenClearBtn" class="btn btn-outline-secondary btn-sm" @click="clearSourceText" :disabled="!sourceText">Clear</button>
              </div>
            </div>

            <!-- Tab: Paste -->
            <div v-if="activeInputTab === 'paste'">
              <label for="listenTextInput" class="visually-hidden">Paste Markdown or plain text to listen</label>
              <textarea
                id="listenTextInput"
                rows="6"
                class="form-control font-monospace"
                placeholder="Paste notes, speeches, formulas ($x^2$), tables, or study explanations..."
                v-model="sourceText"
              ></textarea>
            </div>

            <!-- Tab: Upload (.md / .txt up to 2 MB) -->
            <div
              v-else-if="activeInputTab === 'upload'"
              class="p-4 rounded-3 border border-dashed text-center"
              :class="isDraggingFile ? 'border-primary bg-primary-subtle' : 'bg-body-tertiary'"
              @dragenter.prevent="isDraggingFile = true"
              @dragleave.prevent="isDraggingFile = false"
              @dragover.prevent="isDraggingFile = true"
              @drop.prevent="onFileDrop"
            >
              <i class="bi bi-cloud-arrow-up fs-2 text-primary d-block mb-2" aria-hidden="true"></i>
              <p class="small mb-2">Drag &amp; drop a <code>.md</code> or <code>.txt</code> file here (max 2 MB), or pick a file:</p>
              <input ref="fileInputRef" id="listenFileInput" type="file" accept=".md,.markdown,.txt,text/plain,text/markdown" class="d-none" @change="onFilePicked" />
              <button type="button" id="listenChooseFileBtn" class="btn btn-outline-primary btn-sm ef-touch-target" @click="$refs.fileInputRef?.click()">
                Choose .md or .txt file
              </button>
              <div v-if="uploadedFileName" class="small text-muted mt-2">Loaded: <strong>{{ uploadedFileName }}</strong></div>
            </div>

            <!-- Tab: From Notes draft -->
            <div v-else-if="activeInputTab === 'notes'">
              <div class="d-flex flex-wrap gap-2 align-items-center">
                <label for="listenDraftSelect" class="small fw-semibold mb-0">Notes -&gt; PDF Draft</label>
                <select id="listenDraftSelect" class="form-select form-select-sm flex-grow-1" v-model="selectedDraftId">
                  <option value="">Select a draft...</option>
                  <option v-for="d in notesDrafts" :key="d.draftId" :value="d.draftId">{{ d.name }}</option>
                </select>
                <button type="button" id="listenLoadDraftBtn" class="btn btn-ef-primary btn-sm" :disabled="!selectedDraftId" @click="loadSelectedDraft">Load draft</button>
              </div>
              <p v-if="notesDrafts.length === 0" class="small text-muted mt-2 mb-0">No saved Notes -&gt; PDF drafts on this device yet.</p>
            </div>

            <!-- Tab: From Day summary -->
            <div v-else-if="activeInputTab === 'day'">
              <div class="d-flex flex-wrap gap-2 align-items-center">
                <label for="listenDayDateInput" class="small fw-semibold mb-0">Day Summary Date</label>
                <input id="listenDayDateInput" type="date" class="form-control form-control-sm" style="width: auto;" v-model="daySummaryDate" />
                <button type="button" id="listenLoadDayBtn" class="btn btn-ef-primary btn-sm" :disabled="loadingDay" @click="loadDaySummaryText">
                  {{ loadingDay ? 'Loading...' : 'Load takeaways' }}
                </button>
              </div>
              <div v-if="dayLoadError" class="small text-danger mt-2">{{ dayLoadError }}</div>
            </div>

            <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mt-2 small text-muted ef-tabular">
              <span>{{ sourceText.length.toLocaleString() }} chars &middot; {{ parsed.segments.length }} chunks (~{{ parsed.estimatedMinutes }} min)</span>
              <div class="d-flex flex-wrap gap-2">
                <button type="button" id="listenSampleBtn" class="btn btn-link btn-sm p-0 text-decoration-none" @click="loadSampleSpeech">Load sample</button>
                <button type="button" id="listenSpokenToggleBtn" class="btn btn-link btn-sm p-0 text-decoration-none" @click="showSpokenPreview = !showSpokenPreview" :aria-expanded="showSpokenPreview ? 'true' : 'false'">
                  {{ showSpokenPreview ? 'Hide spoken text' : 'What will be read' }}
                </button>
                <button type="button" id="listenOptionsToggleBtn" class="btn btn-link btn-sm p-0 text-decoration-none" @click="showReadingOptions = !showReadingOptions" :aria-expanded="showReadingOptions ? 'true' : 'false'">
                  Reading options
                </button>
              </div>
            </div>

            <!-- Spoken Text Inspection ("What will be read") -->
            <div v-if="showSpokenPreview" id="listenSpokenPreviewBox" class="mt-3 p-3 rounded border bg-body-tertiary small">
              <div class="fw-semibold mb-1">Spoken version ({{ parsed.totalWords }} words)</div>
              <div v-if="parsed.spokenText" class="ef-mono" style="white-space: pre-wrap; max-height: 180px; overflow-y: auto;">{{ parsed.spokenText }}</div>
              <div v-else class="text-muted">Nothing speakable found with current reading options.</div>
              <div v-if="parsed.warnings.length" class="text-warning mt-2">
                {{ parsed.warnings.length }} formula command(s) skipped safely.
              </div>
            </div>

            <!-- Reading Options Disclosure -->
            <div v-if="showReadingOptions" id="listenReadingOptionsBox" class="mt-3 p-3 rounded border bg-body-tertiary small">
              <div class="row g-2">
                <div class="col-6 col-sm-4">
                  <label class="form-check form-check-label d-flex align-items-center gap-2">
                    <input type="checkbox" class="form-check-input mt-0" v-model="readOpts.headings" @change="persistPrefs" />
                    <span>Read headings</span>
                  </label>
                </div>
                <div class="col-6 col-sm-4">
                  <label class="form-check form-check-label d-flex align-items-center gap-2">
                    <input type="checkbox" class="form-check-input mt-0" v-model="readOpts.speakMath" @change="persistPrefs" />
                    <span>Speak maths</span>
                  </label>
                </div>
                <div class="col-6 col-sm-4">
                  <label class="form-check form-check-label d-flex align-items-center gap-2">
                    <input type="checkbox" class="form-check-input mt-0" v-model="readOpts.readAlt" @change="persistPrefs" />
                    <span>Image alt text</span>
                  </label>
                </div>
                <div class="col-6 col-sm-4">
                  <label class="form-check form-check-label d-flex align-items-center gap-2">
                    <input type="checkbox" class="form-check-input mt-0" v-model="readOpts.skipEmojis" @change="persistPrefs" />
                    <span>Skip emojis</span>
                  </label>
                </div>
                <div class="col-6 col-sm-4">
                  <label class="form-check form-check-label d-flex align-items-center gap-2">
                    <input type="checkbox" class="form-check-input mt-0" v-model="readOpts.expandAbbreviations" @change="persistPrefs" />
                    <span>Expand abbrevs</span>
                  </label>
                </div>
                <div class="col-6 col-sm-4">
                  <label for="listenCodeMode" class="form-label mb-0 fw-semibold">Code blocks</label>
                  <select id="listenCodeMode" class="form-select form-select-sm" v-model="readOpts.codeMode" @change="persistPrefs">
                    <option value="announce">Announce block</option>
                    <option value="skip">Skip</option>
                    <option value="read">Read code</option>
                  </select>
                </div>
                <div class="col-6 col-sm-4">
                  <label for="listenTableMode" class="form-label mb-0 fw-semibold">Tables</label>
                  <select id="listenTableMode" class="form-select form-select-sm" v-model="readOpts.tableMode" @change="persistPrefs">
                    <option value="rows">Row by row</option>
                    <option value="skip">Skip</option>
                  </select>
                </div>
                <div class="col-6 col-sm-4">
                  <label for="listenLinksMode" class="form-label mb-0 fw-semibold">Links</label>
                  <select id="listenLinksMode" class="form-select form-select-sm" v-model="readOpts.readLinks" @change="persistPrefs">
                    <option value="text">Text only</option>
                    <option value="skip">Skip URLs</option>
                  </select>
                </div>
                <div class="col-6 col-sm-4">
                  <label for="listenDateFormat" class="form-label mb-0 fw-semibold">Date order</label>
                  <select id="listenDateFormat" class="form-select form-select-sm" v-model="readOpts.dateFormat" @change="persistPrefs">
                    <option value="DMY">Day / Month</option>
                    <option value="MDY">Month / Day</option>
                  </select>
                </div>
              </div>
            </div>
          </section>

          <!-- Reader View (Tap sentence to jump; active sentence + word highlight) -->
          <section class="ef-card" aria-label="Interactive reader">
            <div class="d-flex justify-content-between align-items-center gap-2 mb-2">
              <h2 class="h6 fw-bold mb-0">Reader View</h2>
              <span class="small text-muted">Tap any sentence to start from there</span>
            </div>

            <div v-if="engineError" class="alert alert-warning small py-2 mb-2" role="alert">
              <i class="bi bi-exclamation-triangle-fill me-1" aria-hidden="true"></i>{{ engineError }}
            </div>

            <div v-if="langMissingAlert" class="alert alert-info small py-2 d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2">
              <span>{{ langMissingAlert }}</span>
              <div class="d-flex gap-1">
                <button type="button" class="btn btn-outline-secondary btn-sm" @click="setMissingPolicy('skip')">Skip</button>
                <button type="button" class="btn btn-outline-primary btn-sm" @click="setMissingPolicy('fallback_english')">Read with English voice</button>
              </div>
            </div>

            <ef-empty-state
              v-if="parsed.segments.length === 0"
              kind="tests"
              title="Nothing ready to read yet"
              description="Paste notes, upload a Markdown or text file, or load a draft/day summary above."
              primary-label="Load sample speech"
              @primary="loadSampleSpeech"
            />

            <div v-else id="listenReaderList" ref="readerListRef" class="ef-listen-reader d-flex flex-column gap-1">
              <div
                v-for="(seg, idx) in parsed.segments"
                :key="seg.id"
                :id="'listen-seg-' + idx"
                role="button"
                tabindex="0"
                class="ef-listen-seg"
                :class="{ 'is-active': idx === currentIndex, 'is-heading': seg.kind === 'heading' }"
                :aria-current="idx === currentIndex ? 'true' : undefined"
                @click="playFromIndex(idx)"
                @keydown.enter.prevent="playFromIndex(idx)"
                @keydown.space.prevent="playFromIndex(idx)"
              >
                <template v-if="idx === currentIndex && activeWordRange.len > 0">
                  <span>{{ seg.spoken.slice(0, activeWordRange.start) }}</span>
                  <mark class="ef-listen-word-active">{{ seg.spoken.slice(activeWordRange.start, activeWordRange.start + activeWordRange.len) }}</mark>
                  <span>{{ seg.spoken.slice(activeWordRange.start + activeWordRange.len) }}</span>
                </template>
                <template v-else>{{ seg.display || seg.spoken }}</template>
              </div>
            </div>
          </section>
        </div>

        <!-- RIGHT COLUMN: Player + Two Study Voice Cards + Privacy & Presets -->
        <div class="col-12 col-lg-5 d-flex flex-column gap-3">
          <!-- Player Card (Sticky bottom bar on mobile <992px) -->
          <section id="listenPlayerCard" class="ef-card ef-listen-player-bar" aria-label="Speech player controls">
            <div class="d-flex justify-content-between align-items-center gap-2 mb-2">
              <div class="small fw-semibold">
                <span class="ef-chip ef-tone-accent ef-tabular">{{ playbackStateLabel }}</span>
                <span class="ms-2 ef-tabular text-muted">{{ parsed.segments.length ? (currentIndex + 1) : 0 }} / {{ parsed.segments.length }}</span>
              </div>
              <span class="small text-muted ef-tabular" v-if="sleepRemainingLabel">
                <i class="bi bi-moon-stars me-1" aria-hidden="true"></i>{{ sleepRemainingLabel }}
              </span>
            </div>

            <div class="progress mb-2" style="height: 8px;" role="progressbar" :aria-valuenow="progressPct" aria-valuemin="0" aria-valuemax="100" aria-label="Playback progress">
              <div class="progress-bar" :style="{ width: progressPct + '%', backgroundColor: 'var(--ef-accent)' }"></div>
            </div>

            <!-- Main transport controls -->
            <div class="d-flex flex-wrap align-items-center justify-content-center gap-1 mb-2">
              <button type="button" id="listenPrevParaBtn" class="btn btn-outline-secondary btn-sm ef-touch-target" title="Previous paragraph" aria-label="Previous paragraph" :disabled="!parsed.segments.length" @click="playerPrevParagraph">
                <i class="bi bi-skip-backward-fill" aria-hidden="true"></i>
              </button>
              <button type="button" id="listenPrevSentBtn" class="btn btn-outline-secondary btn-sm ef-touch-target" title="Previous sentence (Left Arrow)" aria-label="Previous sentence" :disabled="!parsed.segments.length" @click="playerPrevSentence">
                <i class="bi bi-chevron-left" aria-hidden="true"></i>
              </button>
              <button type="button" id="listenPlayPauseBtn" class="btn btn-ef-primary ef-touch-target px-3" :disabled="!parsed.segments.length" @click="togglePlayPause">
                <i class="bi me-1" :class="playbackState === 'playing' ? 'bi-pause-fill' : 'bi-play-fill'" aria-hidden="true"></i>
                <span>{{ playbackState === 'playing' ? 'Pause' : playbackState === 'paused' ? 'Resume' : 'Play' }}</span>
              </button>
              <button type="button" id="listenStopBtn" class="btn btn-outline-secondary btn-sm ef-touch-target" title="Stop" aria-label="Stop" :disabled="playbackState === 'idle'" @click="playerStop">
                <i class="bi bi-stop-fill" aria-hidden="true"></i>
              </button>
              <button type="button" id="listenNextSentBtn" class="btn btn-outline-secondary btn-sm ef-touch-target" title="Next sentence (Right Arrow)" aria-label="Next sentence" :disabled="!parsed.segments.length" @click="playerNextSentence">
                <i class="bi bi-chevron-right" aria-hidden="true"></i>
              </button>
              <button type="button" id="listenNextParaBtn" class="btn btn-outline-secondary btn-sm ef-touch-target" title="Next paragraph" aria-label="Next paragraph" :disabled="!parsed.segments.length" @click="playerNextParagraph">
                <i class="bi bi-skip-forward-fill" aria-hidden="true"></i>
              </button>
            </div>

            <!-- Quick Speed, Sleep Timer, Repeat -->
            <div class="row g-2 small">
              <div class="col-4">
                <label for="listenQuickSpeed" class="form-label mb-0 text-muted">Speed</label>
                <select id="listenQuickSpeed" class="form-select form-select-sm" v-model.number="activeVoiceConfig.rate" @change="persistPrefs">
                  <option :value="0.75">0.75x</option>
                  <option :value="0.9">0.9x</option>
                  <option :value="1">1.0x</option>
                  <option :value="1.15">1.15x</option>
                  <option :value="1.25">1.25x</option>
                  <option :value="1.5">1.5x</option>
                  <option :value="1.75">1.75x</option>
                  <option :value="2">2.0x</option>
                </select>
              </div>
              <div class="col-4">
                <label for="listenSleepSelect" class="form-label mb-0 text-muted">Sleep timer</label>
                <select id="listenSleepSelect" class="form-select form-select-sm" v-model="sleepOption" @change="applySleepTimer">
                  <option value="">Off</option>
                  <option value="5">5 min</option>
                  <option value="10">10 min</option>
                  <option value="15">15 min</option>
                  <option value="30">30 min</option>
                  <option value="end_of_text">End of text</option>
                </select>
              </div>
              <div class="col-4">
                <label for="listenRepeatSelect" class="form-label mb-0 text-muted">Repeat</label>
                <select id="listenRepeatSelect" class="form-select form-select-sm" v-model="repeatMode" @change="applyRepeatMode">
                  <option value="off">Off</option>
                  <option value="sentence">Sentence</option>
                  <option value="all">All</option>
                </select>
              </div>
            </div>
            <div class="small text-muted mt-2 d-none d-lg-block">
              Shortcuts: <kbd>Space</kbd> Play/Pause &middot; <kbd>&larr;</kbd>/<kbd>&rarr;</kbd> Sentence &middot; <kbd>[</kbd>/<kbd>]</kbd> Speed
            </div>
            <div class="small text-muted mt-1 d-lg-none">
              Some mobile browsers pause speech when the screen locks.
            </div>
          </section>

          <!-- Offline Voices Privacy Card & Quick Presets -->
          <section class="ef-card" aria-label="Voice privacy and study presets">
            <div class="d-flex justify-content-between align-items-start gap-2 mb-2">
              <div>
                <label class="form-check form-check-label d-flex align-items-center gap-2 fw-semibold small">
                  <input id="listenOfflineOnlyCheck" type="checkbox" class="form-check-input mt-0" v-model="offlineOnly" @change="onOfflineToggleChange" />
                  <span>Offline voices only (private, stays on device)</span>
                </label>
                <p class="small text-muted mb-0 mt-1">
                  Online voices may send text to your browser&apos;s speech provider; keep this ON for offline privacy.
                </p>
              </div>
            </div>

            <div class="mt-2 pt-2 border-top">
              <div class="small fw-semibold mb-1">Mood / Pace Presets</div>
              <div class="d-flex flex-wrap gap-1">
                <button
                  v-for="pre in builtInPresets"
                  :key="pre.id"
                  type="button"
                  class="btn btn-outline-secondary btn-sm"
                  @click="applyMoodPreset(pre)"
                >{{ pre.label }}</button>
                <button type="button" id="listenSavePresetBtn" class="btn btn-outline-primary btn-sm" @click="saveCustomPreset">Save as my preset</button>
                <button v-if="savedCustomPreset" type="button" class="btn btn-outline-secondary btn-sm" @click="applyMoodPreset(savedCustomPreset)">My Preset</button>
              </div>
            </div>
          </section>

          <!-- Study Voice Cards (Female & Male) -->
          <section
            v-for="genderKey in ['female', 'male']"
            :key="genderKey"
            :id="genderKey === 'female' ? 'listenVoiceCardFemale' : 'listenVoiceCardMale'"
            class="ef-card ef-voice-card"
            :class="{ 'is-selected': activeGender === genderKey }"
            :aria-label="genderKey === 'female' ? 'Study Voice - Female' : 'Study Voice - Male'"
          >
            <div class="d-flex justify-content-between align-items-start gap-2 mb-2">
              <div>
                <div class="d-flex flex-wrap align-items-center gap-2">
                  <h2 class="h6 fw-bold mb-0">{{ genderKey === 'female' ? 'Study Voice - Female' : 'Study Voice - Male' }}</h2>
                  <span v-if="resolvedInfo(genderKey).classified" class="ef-chip" :class="resolvedInfo(genderKey).classified.localService ? 'ef-tone-success' : 'ef-tone-info'">
                    {{ resolvedInfo(genderKey).classified.localService ? 'On this device' : 'Online voice' }}
                  </span>
                </div>
                <div class="small text-muted mt-1">
                  <template v-if="resolvedInfo(genderKey).classified">
                    {{ resolvedInfo(genderKey).classified.name }} &middot; {{ resolvedInfo(genderKey).classified.lang }}
                  </template>
                  <template v-else>No matching voice available under current filter</template>
                </div>
              </div>
              <button
                type="button"
                class="btn btn-sm ef-touch-target"
                :class="activeGender === genderKey ? 'btn-ef-primary' : 'btn-outline-secondary'"
                @click="selectGenderPreset(genderKey)"
              >
                {{ activeGender === genderKey ? 'Selected' : 'Use voice' }}
              </button>
            </div>

            <div v-if="resolvedInfo(genderKey).warning" class="small text-warning mb-2">
              <i class="bi bi-info-circle me-1" aria-hidden="true"></i>{{ resolvedInfo(genderKey).warning }}
              <button type="button" class="btn btn-link btn-sm p-0 ms-1" @click="voiceHelpOpen = !voiceHelpOpen">How to install voices</button>
            </div>

            <div class="row g-2 small">
              <div class="col-6">
                <label :for="'pitch-' + genderKey" class="form-label mb-0">Pitch: <strong class="ef-tabular">{{ voiceConfigs[genderKey].pitch.toFixed(2) }}</strong></label>
                <input :id="'pitch-' + genderKey" type="range" min="0.5" max="2.0" step="0.05" class="form-range" v-model.number="voiceConfigs[genderKey].pitch" @change="persistPrefs" />
              </div>
              <div class="col-6">
                <label :for="'speed-' + genderKey" class="form-label mb-0">Speed: <strong class="ef-tabular">{{ voiceConfigs[genderKey].rate.toFixed(2) }}x</strong></label>
                <input :id="'speed-' + genderKey" type="range" min="0.5" max="2.0" step="0.05" class="form-range" v-model.number="voiceConfigs[genderKey].rate" @change="persistPrefs" />
              </div>
              <div class="col-6">
                <label :for="'vol-' + genderKey" class="form-label mb-0">Volume: <strong class="ef-tabular">{{ Math.round(voiceConfigs[genderKey].volume * 100) }}%</strong></label>
                <input :id="'vol-' + genderKey" type="range" min="0" max="1" step="0.05" class="form-range" v-model.number="voiceConfigs[genderKey].volume" @change="persistPrefs" />
              </div>
              <div class="col-6">
                <label :for="'pause-' + genderKey" class="form-label mb-0">Pause length: <strong class="ef-tabular">{{ voiceConfigs[genderKey].pauseScale.toFixed(2) }}x</strong></label>
                <input :id="'pause-' + genderKey" type="range" min="0.5" max="2.0" step="0.1" class="form-range" v-model.number="voiceConfigs[genderKey].pauseScale" @change="persistPrefs" />
              </div>
            </div>

            <div class="d-flex gap-2 mt-2">
              <button type="button" :id="'testVoice-' + genderKey" class="btn btn-outline-primary btn-sm" @click="testStudyVoice(genderKey)">Test</button>
              <button type="button" :id="'resetVoice-' + genderKey" class="btn btn-outline-secondary btn-sm" @click="resetStudyVoice(genderKey)">Reset</button>
            </div>
          </section>

          <div v-if="voiceHelpOpen" class="ef-card small">
            <div class="d-flex justify-content-between align-items-center mb-2">
              <strong>Install More Voices on Your Device</strong>
              <button type="button" class="btn-close" aria-label="Close voice install guide" @click="voiceHelpOpen = false"></button>
            </div>
            <ul class="mb-0 ps-3">
              <li v-for="g in installGuides" :key="g.os"><strong>{{ g.os }}:</strong> {{ g.steps }}</li>
            </ul>
          </div>
        </div>
      </div>

      <!-- VOICE LAB SHEET ("Advanced: all device voices") -->
      <ef-sheet :open="voiceLabOpen" title="Voice Lab — All Device Voices" @close="voiceLabOpen = false">
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
          <span class="small text-muted">{{ classifiedVoices.length }} voices discovered on this browser</span>
          <button type="button" id="copyVoiceReportBtn" class="btn btn-outline-primary btn-sm" @click="copyVoiceReport">
            <i class="bi bi-clipboard me-1" aria-hidden="true"></i>Copy device voice report
          </button>
        </div>
        <div class="mb-3">
          <label for="voiceLabSampleText" class="form-label small fw-semibold">Free test text</label>
          <input id="voiceLabSampleText" type="text" class="form-control form-control-sm" v-model="voiceLabSampleText" placeholder="Type any test line..." />
        </div>
        <div v-if="classifiedVoices.length === 0" class="small text-muted">No voices reported by speechSynthesis.getVoices().</div>
        <div v-else class="d-flex flex-column gap-2" style="max-height: 440px; overflow-y: auto;">
          <div v-for="v in classifiedVoices" :key="v.voiceURI + '-' + v.name" class="p-2 rounded border bg-body-tertiary small d-flex justify-content-between align-items-center gap-2">
            <div class="min-w-0">
              <div class="fw-semibold text-truncate">{{ v.name }}</div>
              <div class="d-flex flex-wrap gap-1 mt-1">
                <span class="ef-chip ef-tone-neutral">{{ v.lang }}</span>
                <span class="ef-chip" :class="v.localService ? 'ef-tone-success' : 'ef-tone-info'">{{ v.localService ? 'On this device' : 'Online voice' }}</span>
                <span v-if="v.default" class="ef-chip ef-tone-accent">Default</span>
                <span class="ef-chip ef-tone-neutral">{{ v.gender }} &middot; {{ v.quality }}</span>
              </div>
            </div>
            <button type="button" class="btn btn-outline-primary btn-sm flex-shrink-0" @click="speakLabVoice(v)">Play</button>
          </div>
        </div>
      </ef-sheet>

      <!-- PRONUNCIATION DICTIONARY SHEET -->
      <ef-sheet :open="dictSheetOpen" title="Pronunciation Dictionary" @close="dictSheetOpen = false">
        <p class="small text-muted mb-3">Override how technical terms or acronyms are spoken aloud.</p>
        <form @submit.prevent="addDictEntry" class="row g-2 mb-3">
          <div class="col-5">
            <label for="dictTermInput" class="visually-hidden">Term</label>
            <input id="dictTermInput" type="text" class="form-control form-control-sm" placeholder="Term (e.g. AUC)" v-model="dictTerm" required />
          </div>
          <div class="col-5">
            <label for="dictSpokenInput" class="visually-hidden">Spoken form</label>
            <input id="dictSpokenInput" type="text" class="form-control form-control-sm" placeholder="Spoken (e.g. area under curve)" v-model="dictSpoken" required />
          </div>
          <div class="col-2">
            <button type="submit" class="btn btn-ef-primary btn-sm w-100">Add</button>
          </div>
          <div class="col-12">
            <label class="form-check form-check-label small d-flex align-items-center gap-2">
              <input type="checkbox" class="form-check-input mt-0" v-model="dictCaseSensitive" />
              <span>Case sensitive match</span>
            </label>
          </div>
        </form>
        <div class="d-flex gap-2 mb-3">
          <button type="button" class="btn btn-outline-secondary btn-sm" @click="exportDictJson">Export JSON</button>
          <input ref="dictImportRef" type="file" accept=".json,application/json" class="d-none" @change="importDictJson" />
          <button type="button" class="btn btn-outline-secondary btn-sm" @click="$refs.dictImportRef?.click()">Import JSON</button>
        </div>
        <div class="d-flex flex-column gap-1" style="max-height: 360px; overflow-y: auto;">
          <div v-for="(item, idx) in pronunciationDict" :key="item.term + '-' + idx" class="p-2 rounded border bg-body-tertiary small d-flex justify-content-between align-items-center gap-2">
            <div>
              <strong>{{ item.term }}</strong> &rarr; {{ item.spoken }}
              <span v-if="item.caseSensitive" class="text-muted">(exact case)</span>
            </div>
            <button type="button" class="btn btn-outline-danger btn-sm" :aria-label="'Remove ' + item.term" @click="removeDictEntry(idx)">&times;</button>
          </div>
        </div>
      </ef-sheet>

      <!-- AI FORMATTER PROMPT SHEET -->
      <ef-sheet :open="formatterSheetOpen" title="AI Listen Formatter Prompt" @close="formatterSheetOpen = false">
        <p class="small text-muted mb-2">
          Copy this prompt into ChatGPT, Claude, or Gemini to turn messy notes, PDFs, or chapters into clean, natural-sounding Markdown for Listen.
        </p>
        <div class="d-flex gap-2 mb-2">
          <button type="button" id="copyListenFormatterBtn" class="btn btn-ef-primary btn-sm" @click="copyListenFormatterPrompt">
            <i class="bi bi-clipboard me-1" aria-hidden="true"></i>Copy prompt
          </button>
        </div>
        <label for="listenFormatterPromptBox" class="visually-hidden">AI Listen Formatter Prompt</label>
        <textarea id="listenFormatterPromptBox" class="form-control form-control-sm font-monospace" rows="13" readonly :value="listenFormatterPrompt"></textarea>
      </ef-sheet>
    </div>
  `,

  setup() {
    const { ref, reactive, computed, onMounted, onUnmounted, watch, nextTick } = Vue;
    const route = VueRouter.useRoute();
    const SP = window.SpeechPipeline;
    const VC = window.VoiceCatalog;
    const TE = window.TtsEngine;

    const inputTabs = [
      { id: "paste", label: "Paste" },
      { id: "upload", label: "Upload" },
      { id: "notes", label: "From Notes draft" },
      { id: "day", label: "From Day summary" },
    ];
    const activeInputTab = ref("paste");
    const sourceText = ref("");
    const langMode = ref("auto");
    const isDraggingFile = ref(false);
    const uploadedFileName = ref("");
    const fileInputRef = ref(null);

    const notesDrafts = ref([]);
    const selectedDraftId = ref("");
    const daySummaryDate = ref(new Date().toISOString().slice(0, 10));
    const loadingDay = ref(false);
    const dayLoadError = ref("");

    const showSpokenPreview = ref(false);
    const showReadingOptions = ref(false);
    const voiceLabOpen = ref(false);
    const dictSheetOpen = ref(false);
    const formatterSheetOpen = ref(false);
    const voiceHelpOpen = ref(false);

    const listenFormatterPrompt = [
      "Format my study material into clean Markdown optimized for ExamForge Listen (text-to-speech).",
      "",
      "Rules (follow strictly):",
      "1. Output ONLY the formatted Markdown ready to paste — no intro, explanation, or outer code fence.",
      "2. Use clear # / ## headings and concise, natural sentences (keep long sentences broken cleanly so clauses stay under ~180 characters).",
      "3. Convert formulas cleanly into LaTeX ($...$ inline, $$...$$ display) and spell out or clarify unclear symbols; never use broken Unicode fractions (use \\frac{a}{b}).",
      "4. Keep currency symbols (₹50, ₹1,00,000, $10), units (km/h, kg, m/s^2), dates, and chemical formulas (H2O, CO2) in standard plain text outside $...$.",
      "5. Highlight key takeaways using clean callout cards so Listen announces their labels:",
      "   > [!NOTE] / > [!TIP] / > [!WARNING] / > [FORMULA]",
      "6. Insert [pause 1.5s] or [pause 2s] (0.2s-10s) on a line or between sections where a reflection pause helps.",
      "7. Put code inside labeled fences (python, sql, js) and tabular data in compact pipe tables, or summarize verbose boilerplate before code/tables.",
      "8. For bilingual / Hinglish notes, write Hindi cleanly in Devanagari ending with । and Telugu in Telugu script so language voices switch accurately.",
      "9. Strip noisy PDF artifacts (page numbers, headers/footers, decorative symbols, raw HTML).",
    ].join("\n");

    const offlineOnly = ref(true);
    const activeGender = ref("female");
    const defaultVoiceConfig = () => ({ pitch: 1.0, rate: 1.0, volume: 1.0, pauseScale: 1.0 });
    const voiceConfigs = reactive({
      female: defaultVoiceConfig(),
      male: defaultVoiceConfig(),
    });
    const builtInPresets = [
      { id: "calm", label: "Calm study", pitch: 0.95, rate: 0.9, volume: 0.9, pauseScale: 1.2 },
      { id: "focus", label: "Focus", pitch: 1.0, rate: 1.0, volume: 1.0, pauseScale: 1.0 },
      { id: "energetic", label: "Energetic", pitch: 1.08, rate: 1.12, volume: 1.0, pauseScale: 0.85 },
      { id: "fast", label: "Fast revision", pitch: 1.0, rate: 1.4, volume: 1.0, pauseScale: 0.7 },
    ];
    const savedCustomPreset = ref(null);

    const readOpts = reactive({
      headings: true,
      codeMode: "announce",
      tableMode: "rows",
      speakMath: true,
      readLinks: "text",
      readAlt: true,
      skipEmojis: true,
      expandAbbreviations: true,
      dateFormat: "DMY",
    });

    const pronunciationDict = ref([...(SP?.DEFAULT_PRONUNCIATION_DICT || [])]);
    const dictTerm = ref("");
    const dictSpoken = ref("");
    const dictCaseSensitive = ref(false);
    const dictImportRef = ref(null);

    const rawVoices = ref([]);
    const playbackState = ref("idle");
    const currentIndex = ref(0);
    const activeWordRange = reactive({ start: 0, len: 0 });
    const sleepOption = ref("");
    const sleepRemainingMs = ref(0);
    const repeatMode = ref("off");
    const engineError = ref("");
    const langMissingAlert = ref("");
    const liveAnnouncement = ref("");
    const voiceLabSampleText = ref("ExamForge helps you study calmly and retain core formulas.");
    const readerListRef = ref(null);

    let sleepCountdownTimer = null;

    const activeVoiceConfig = computed(() => voiceConfigs[activeGender.value]);
    const classifiedVoices = computed(() => (VC ? rawVoices.value.map((v) => VC.classifyVoice(v)) : []));
    const installGuides = computed(() => VC?.OS_INSTALL_GUIDES || []);

    const parsed = computed(() => {
      if (!SP) {
        return { segments: [], spokenText: "", detectedLangs: [], maxChunkLen: 0, totalWords: 0, estimatedMinutes: 0, warnings: [] };
      }
      return SP.buildSpeechSegments(
        sourceText.value,
        {
          ...readOpts,
          langMode: langMode.value,
          defaultEnglishLang: langMode.value !== "auto" && langMode.value.startsWith("en") ? langMode.value : "en-IN",
          pauseScale: activeVoiceConfig.value.pauseScale,
          customDictionary: pronunciationDict.value,
        },
        window.marked || null
      );
    });

    const targetEnglishLang = computed(() => (langMode.value !== "auto" ? langMode.value : parsed.value.detectedLangs[0] || "en-IN"));

    function resolvedInfo(gKey) {
      if (!VC) return { voice: null, classified: null, warning: "" };
      return VC.resolveStudyVoice(rawVoices.value, gKey, targetEnglishLang.value, { offlineOnly: offlineOnly.value });
    }

    const playbackStateLabel = computed(() => {
      if (playbackState.value === "playing") return "Playing";
      if (playbackState.value === "paused") return "Paused";
      return "Ready";
    });

    const progressPct = computed(() => {
      const tot = parsed.value.segments.length;
      if (!tot) return 0;
      return Math.min(100, Math.round(((currentIndex.value + (playbackState.value === "idle" && currentIndex.value === 0 ? 0 : 1)) / tot) * 100));
    });

    const sleepRemainingLabel = computed(() => {
      if (sleepOption.value === "end_of_text") return "Stops at end";
      if (!sleepRemainingMs.value) return "";
      const secs = Math.ceil(sleepRemainingMs.value / 1000);
      const m = Math.floor(secs / 60);
      const s = secs % 60;
      return `${m}:${String(s).padStart(2, "0")}`;
    });

    const player = TE
      ? TE.createPlayer({
          getVoices: () => rawVoices.value,
          getParams: () => ({
            presetGender: activeGender.value,
            rate: activeVoiceConfig.value.rate,
            pitch: activeVoiceConfig.value.pitch,
            volume: activeVoiceConfig.value.volume,
            pauseScale: activeVoiceConfig.value.pauseScale,
            offlineOnly: offlineOnly.value,
          }),
          onEvent: (ev) => {
            if (ev.type === "state_change") {
              playbackState.value = ev.state;
              if (ev.state === "idle") {
                activeWordRange.start = 0;
                activeWordRange.len = 0;
                clearInterval(sleepCountdownTimer);
                sleepRemainingMs.value = 0;
                if (ev.reason === "completed") {
                  currentIndex.value = 0;
                  liveAnnouncement.value = "Playback finished.";
                } else if (ev.reason === "sleep_timer") {
                  liveAnnouncement.value = "Sleep timer stopped playback.";
                }
              }
            } else if (ev.type === "segment_start") {
              currentIndex.value = ev.index;
              activeWordRange.start = 0;
              activeWordRange.len = 0;
              engineError.value = "";
              scrollActiveSentenceIntoView(ev.index);
            } else if (ev.type === "seek") {
              currentIndex.value = ev.index;
              activeWordRange.start = 0;
              activeWordRange.len = 0;
            } else if (ev.type === "word_boundary") {
              activeWordRange.start = ev.charIndex || 0;
              activeWordRange.len = ev.charLength || 0;
            } else if (ev.type === "lang_warning") {
              langMissingAlert.value = ev.warning || "";
            } else if (ev.type === "error") {
              engineError.value = ev.message || "Speech playback failed.";
              liveAnnouncement.value = engineError.value;
            }
          },
        })
      : null;

    function scrollActiveSentenceIntoView(idx) {
      nextTick(() => {
        const el = document.getElementById(`listen-seg-${idx}`);
        if (!el) return;
        const reduced = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
        try {
          el.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "nearest" });
        } catch (_) {}
      });
    }

    function togglePlayPause() {
      if (!player || !parsed.value.segments.length) return;
      engineError.value = "";
      if (playbackState.value === "playing") {
        player.pause();
        liveAnnouncement.value = "Paused";
      } else if (playbackState.value === "paused") {
        player.resume();
        liveAnnouncement.value = "Resumed";
      } else {
        player.play(parsed.value.segments, currentIndex.value);
        liveAnnouncement.value = "Playing";
      }
    }

    function playFromIndex(idx) {
      if (!player || !parsed.value.segments.length) return;
      currentIndex.value = idx;
      player.play(parsed.value.segments, idx);
    }

    function playerStop() {
      player?.stop("user");
      currentIndex.value = 0;
    }

    function playerPrevSentence() {
      player?.setQueue(parsed.value.segments);
      player?.prevSentence();
      currentIndex.value = player?.getState().index ?? currentIndex.value;
    }

    function playerNextSentence() {
      player?.setQueue(parsed.value.segments);
      player?.nextSentence();
      currentIndex.value = player?.getState().index ?? currentIndex.value;
    }

    function playerPrevParagraph() {
      player?.setQueue(parsed.value.segments);
      player?.prevParagraph();
      currentIndex.value = player?.getState().index ?? currentIndex.value;
    }

    function playerNextParagraph() {
      player?.setQueue(parsed.value.segments);
      player?.nextParagraph();
      currentIndex.value = player?.getState().index ?? currentIndex.value;
    }

    function applySleepTimer() {
      clearInterval(sleepCountdownTimer);
      sleepRemainingMs.value = 0;
      if (!player) return;
      if (!sleepOption.value) {
        player.setSleepTimer(null);
        return;
      }
      if (sleepOption.value === "end_of_text") {
        player.setSleepTimer("end_of_text");
        return;
      }
      const mins = Number(sleepOption.value);
      player.setSleepTimer(mins);
      sleepRemainingMs.value = mins * 60 * 1000;
      sleepCountdownTimer = setInterval(() => {
        sleepRemainingMs.value = player.getState().sleepRemainingMs;
        if (sleepRemainingMs.value <= 0) clearInterval(sleepCountdownTimer);
      }, 1000);
    }

    function applyRepeatMode() {
      player?.setRepeatMode(repeatMode.value);
      persistPrefs();
    }

    function setMissingPolicy(pol) {
      player?.setMissingLangPolicy(pol);
      langMissingAlert.value = "";
      store.toast(pol === "fallback_english" ? "Reading missing-language segments with English voice." : "Skipping segments without an installed voice.", "info");
    }

    function selectGenderPreset(gKey) {
      activeGender.value = gKey;
      persistPrefs();
    }

    function applyMoodPreset(pre) {
      if (!pre) return;
      const cfg = voiceConfigs[activeGender.value];
      cfg.pitch = Number(pre.pitch ?? 1.0);
      cfg.rate = Number(pre.rate ?? 1.0);
      cfg.volume = Number(pre.volume ?? 1.0);
      cfg.pauseScale = Number(pre.pauseScale ?? 1.0);
      persistPrefs();
      store.toast(`Applied "${pre.label}" to ${activeGender.value} voice.`, "info");
    }

    function saveCustomPreset() {
      const cfg = voiceConfigs[activeGender.value];
      savedCustomPreset.value = { id: "custom", label: "My Preset", pitch: cfg.pitch, rate: cfg.rate, volume: cfg.volume, pauseScale: cfg.pauseScale };
      persistPrefs();
      store.toast("Saved current sliders as your personal preset.", "success");
    }

    function resetStudyVoice(gKey) {
      Object.assign(voiceConfigs[gKey], defaultVoiceConfig());
      persistPrefs();
    }

    function onOfflineToggleChange() {
      persistPrefs();
      if (!offlineOnly.value) {
        store.toast("Online voices enabled: spoken text may be sent to your browser's speech provider.", "info");
      }
    }

    function testStudyVoice(gKey) {
      if (!SP || !player) return;
      selectGenderPreset(gKey);
      const testLine = gKey === "female"
        ? "Hello! This is your Female Study Voice, ready for calm revision."
        : "Hello! This is your Male Study Voice, ready for calm revision.";
      const res = SP.buildSpeechSegments(testLine, { langMode: langMode.value }, window.marked || null);
      if (res.segments.length) {
        player.play(res.segments, 0);
      }
    }

    function speakLabVoice(vInfo) {
      const synth = window.speechSynthesis;
      const Utter = window.SpeechSynthesisUtterance;
      if (!synth || !Utter) {
        store.toast("Speech synthesis unavailable in this browser.", "warning");
        return;
      }
      try {
        synth.cancel();
        const u = new Utter(voiceLabSampleText.value || "Hello, testing this device voice.");
        u.lang = vInfo.lang;
        if (vInfo.raw) u.voice = vInfo.raw;
        synth.speak(u);
      } catch (e) {
        store.toast(e?.message || "Could not speak sample.", "error");
      }
    }

    async function copyVoiceReport() {
      if (!VC) return;
      const rep = VC.buildVoiceReport(rawVoices.value, {
        userAgent: navigator.userAgent,
        platform: navigator.platform,
      });
      const jsonStr = JSON.stringify(rep, null, 2);
      try {
        if (navigator.clipboard?.writeText) await navigator.clipboard.writeText(jsonStr);
        store.toast("Device voice report JSON copied!", "success");
      } catch (_) {
        store.toast("Voice report prepared.", "info");
      }
    }

    function clearSourceText() {
      playerStop();
      sourceText.value = "";
      uploadedFileName.value = "";
    }

    function loadSampleSpeech() {
      sourceText.value = [
        "# Backpropagation & Gradient Descent",
        "",
        "> [!TIP]",
        "> Focus on understanding the chain rule rather than memorizing isolated derivatives.",
        "",
        "In a 2-layer neural network, the loss gradient scales with $\\frac{\\partial L}{\\partial w} = \\delta \\cdot x$, while $x^2 + y^2 = r^2$ models distance.",
        "",
        "[pause 1.5s]",
        "",
        "- First step: compute forward activations using ReLU and PyTorch tensors.",
        "- Second step: compare accuracy (85.4%) on ₹1,00,000 simulated data points from 03/04/2026.",
        "- आज हम Backpropagation और Chain Rule दोनों का अभ्यास करेंगे।",
      ].join("\n");
      activeInputTab.value = "paste";
      currentIndex.value = 0;
    }

    async function readUploadedFile(file) {
      if (!file) return;
      if (file.size > 2 * 1024 * 1024) {
        store.toast("File exceeds 2 MB limit.", "error");
        return;
      }
      const txt = await file.text();
      sourceText.value = txt.replace(/^\uFEFF/, "");
      uploadedFileName.value = file.name;
      currentIndex.value = 0;
      store.toast(`Loaded "${file.name}" for listening.`, "success");
    }

    function onFilePicked(e) {
      const f = e.target?.files?.[0];
      if (f) readUploadedFile(f);
      if (e.target) e.target.value = "";
    }

    function onFileDrop(e) {
      isDraggingFile.value = false;
      const f = e.dataTransfer?.files?.[0];
      if (f) readUploadedFile(f);
    }

    async function loadSelectedDraft() {
      const d = notesDrafts.value.find((x) => x.draftId === selectedDraftId.value);
      if (!d) return;
      sourceText.value = d.content || "";
      currentIndex.value = 0;
      store.toast(`Loaded draft "${d.name}".`, "success");
    }

    async function loadDaySummaryText() {
      if (!daySummaryDate.value) return;
      loadingDay.value = true;
      dayLoadError.value = "";
      try {
        const res = await api.get(`/api/review/day/${encodeURIComponent(daySummaryDate.value)}`);
        const items = res.takeaways || [];
        if (!items.length) {
          dayLoadError.value = `No mistakes or starred takeaways found on ${daySummaryDate.value}.`;
          return;
        }
        const lines = [`# Rules & Takeaways — ${res.heading || daySummaryDate.value}`, ""];
        items.forEach((t, idx) => {
          lines.push(`${idx + 1}. (${t.subject || "General"}) ${t.text}`);
        });
        sourceText.value = lines.join("\n");
        currentIndex.value = 0;
        store.toast(`Loaded ${items.length} takeaways from ${daySummaryDate.value}.`, "success");
      } catch (e) {
        dayLoadError.value = e?.message || "Could not load day summary.";
      } finally {
        loadingDay.value = false;
      }
    }

    async function copyListenFormatterPrompt() {
      try {
        await navigator.clipboard.writeText(listenFormatterPrompt);
        store.toast("Listen AI Formatter prompt copied!", "success");
      } catch (_) {
        const box = document.getElementById("listenFormatterPromptBox");
        if (box) {
          box.focus();
          box.select();
        }
        store.toast("Selected prompt — press Ctrl/Cmd+C to copy.", "info");
      }
    }

    function addDictEntry() {
      const t = dictTerm.value.trim();
      const sp = dictSpoken.value.trim();
      if (!t || !sp) return;
      pronunciationDict.value.push({ term: t, spoken: sp, caseSensitive: Boolean(dictCaseSensitive.value) });
      dictTerm.value = "";
      dictSpoken.value = "";
      dictCaseSensitive.value = false;
      persistPrefs();
    }

    function removeDictEntry(idx) {
      pronunciationDict.value.splice(idx, 1);
      persistPrefs();
    }

    function exportDictJson() {
      const blob = new Blob([JSON.stringify(pronunciationDict.value, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "examforge-pronunciation.json";
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 500);
    }

    async function importDictJson(e) {
      const f = e.target?.files?.[0];
      if (!f) return;
      try {
        const parsedJson = JSON.parse(await f.text());
        if (!Array.isArray(parsedJson)) throw new Error("Invalid dictionary JSON array.");
        pronunciationDict.value = parsedJson
          .filter((x) => x && typeof x.term === "string" && typeof x.spoken === "string")
          .slice(0, 200);
        persistPrefs();
        store.toast("Pronunciation dictionary imported.", "success");
      } catch (err) {
        store.toast(err.message || "Invalid JSON file.", "error");
      }
      if (e.target) e.target.value = "";
    }

    async function persistPrefs() {
      const uid = store.user?.id;
      if (!uid) return;
      const payload = JSON.parse(
        JSON.stringify({
          activeGender: activeGender.value,
          offlineOnly: offlineOnly.value,
          langMode: langMode.value,
          repeatMode: repeatMode.value,
          voiceConfigs: {
            female: { ...voiceConfigs.female },
            male: { ...voiceConfigs.male },
          },
          savedCustomPreset: savedCustomPreset.value,
          readOpts: { ...readOpts },
          pronunciationDict: pronunciationDict.value,
        })
      );
      try {
        if (typeof localStorage !== "undefined") {
          localStorage.setItem(`ef_listen_prefs_v1_${uid}`, JSON.stringify(payload));
        }
      } catch (_) {}
      if (typeof localDb !== "undefined" && localDb.setPref) {
        try {
          await localDb.setPref(uid, "listen_prefs_v1", payload);
        } catch (_) {}
      }
    }

    async function restorePrefsAndHandoff() {
      const uid = store.user?.id;
      if (uid) {
        let saved = null;
        if (typeof localDb !== "undefined") {
          if (localDb.listNotesDrafts) {
            notesDrafts.value = await localDb.listNotesDrafts(uid).catch(() => []);
          }
          if (localDb.getPref) {
            saved = await localDb.getPref(uid, "listen_prefs_v1", null).catch(() => null);
          }
        }
        if (!saved && typeof localStorage !== "undefined") {
          try {
            const raw = localStorage.getItem(`ef_listen_prefs_v1_${uid}`);
            if (raw) saved = JSON.parse(raw);
          } catch (_) {}
        }
        if (saved && typeof saved === "object") {
          if (saved.activeGender === "male" || saved.activeGender === "female") activeGender.value = saved.activeGender;
          if (typeof saved.offlineOnly === "boolean") offlineOnly.value = saved.offlineOnly;
          if (saved.langMode) langMode.value = saved.langMode;
          if (saved.repeatMode) {
            repeatMode.value = saved.repeatMode;
            player?.setRepeatMode(saved.repeatMode);
          }
          if (saved.voiceConfigs?.female) Object.assign(voiceConfigs.female, saved.voiceConfigs.female);
          if (saved.voiceConfigs?.male) Object.assign(voiceConfigs.male, saved.voiceConfigs.male);
          if (saved.savedCustomPreset) savedCustomPreset.value = saved.savedCustomPreset;
          if (saved.readOpts) Object.assign(readOpts, saved.readOpts);
          if (Array.isArray(saved.pronunciationDict)) pronunciationDict.value = saved.pronunciationDict;
        }
        if (typeof localDb !== "undefined" && localDb.getPref) {
          const handoff = await localDb.getPref(uid, "listen_handoff", null).catch(() => null);
          if (handoff && handoff.content && route.query?.from) {
            sourceText.value = handoff.content;
            await localDb.setPref(uid, "listen_handoff", null).catch(() => {});
          }
        }
      }
      if (!sourceText.value && typeof sessionStorage !== "undefined") {
        const ss = sessionStorage.getItem("ef_listen_handoff");
        if (ss && route.query?.from) {
          sourceText.value = ss;
          sessionStorage.removeItem("ef_listen_handoff");
        }
      }
      if (route.query?.date && /^\d{4}-\d{2}-\d{2}$/.test(String(route.query.date))) {
        daySummaryDate.value = String(route.query.date);
        if (!sourceText.value) await loadDaySummaryText();
      }
    }

    function onGlobalListenKeydown(e) {
      if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName) || document.activeElement?.isContentEditable) {
        return;
      }
      if (voiceLabOpen.value || dictSheetOpen.value) return;
      if (e.code === "Space") {
        e.preventDefault();
        togglePlayPause();
      } else if (e.key === "ArrowLeft") {
        e.preventDefault();
        playerPrevSentence();
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        playerNextSentence();
      } else if (e.key === "[") {
        e.preventDefault();
        const next = Math.max(0.5, Math.round((activeVoiceConfig.value.rate - 0.1) * 100) / 100);
        activeVoiceConfig.value.rate = next;
        persistPrefs();
      } else if (e.key === "]") {
        e.preventDefault();
        const next = Math.min(2.0, Math.round((activeVoiceConfig.value.rate + 0.1) * 100) / 100);
        activeVoiceConfig.value.rate = next;
        persistPrefs();
      }
    }

    async function refreshVoices() {
      if (!TE || typeof window === "undefined" || !window.speechSynthesis) return;
      rawVoices.value = await TE.discoverVoices(window.speechSynthesis, { maxWaitMs: 1200 });
    }

    watch(sourceText, () => {
      if (currentIndex.value >= parsed.value.segments.length) {
        currentIndex.value = 0;
      }
    });

    watch(
      () => store.user?.id,
      async (uid, oldUid) => {
        if (uid && uid !== oldUid) {
          await restorePrefsAndHandoff();
        }
      }
    );

    onMounted(async () => {
      window.addEventListener("keydown", onGlobalListenKeydown);
      if (typeof window !== "undefined" && window.speechSynthesis?.addEventListener) {
        window.speechSynthesis.addEventListener("voiceschanged", refreshVoices);
      }
      await Promise.all([refreshVoices(), restorePrefsAndHandoff()]);
    });

    onUnmounted(() => {
      window.removeEventListener("keydown", onGlobalListenKeydown);
      clearInterval(sleepCountdownTimer);
      if (typeof window !== "undefined" && window.speechSynthesis?.removeEventListener) {
        window.speechSynthesis.removeEventListener("voiceschanged", refreshVoices);
      }
      player?.stop("unmount");
    });

    return {
      inputTabs,
      activeInputTab,
      sourceText,
      langMode,
      isDraggingFile,
      uploadedFileName,
      fileInputRef,
      notesDrafts,
      selectedDraftId,
      daySummaryDate,
      loadingDay,
      dayLoadError,
      showSpokenPreview,
      showReadingOptions,
      voiceLabOpen,
      dictSheetOpen,
      formatterSheetOpen,
      listenFormatterPrompt,
      copyListenFormatterPrompt,
      voiceHelpOpen,
      offlineOnly,
      activeGender,
      voiceConfigs,
      activeVoiceConfig,
      builtInPresets,
      savedCustomPreset,
      readOpts,
      pronunciationDict,
      dictTerm,
      dictSpoken,
      dictCaseSensitive,
      dictImportRef,
      classifiedVoices,
      installGuides,
      parsed,
      resolvedInfo,
      playbackState,
      playbackStateLabel,
      currentIndex,
      activeWordRange,
      progressPct,
      sleepOption,
      sleepRemainingLabel,
      repeatMode,
      engineError,
      langMissingAlert,
      liveAnnouncement,
      voiceLabSampleText,
      readerListRef,
      togglePlayPause,
      playFromIndex,
      playerStop,
      playerPrevSentence,
      playerNextSentence,
      playerPrevParagraph,
      playerNextParagraph,
      applySleepTimer,
      applyRepeatMode,
      setMissingPolicy,
      selectGenderPreset,
      applyMoodPreset,
      saveCustomPreset,
      resetStudyVoice,
      onOfflineToggleChange,
      testStudyVoice,
      speakLabVoice,
      copyVoiceReport,
      clearSourceText,
      loadSampleSpeech,
      onFilePicked,
      onFileDrop,
      loadSelectedDraft,
      loadDaySummaryText,
      addDictEntry,
      removeDictEntry,
      exportDictJson,
      importDictJson,
      persistPrefs,
    };
  },
};
if (typeof window !== "undefined") window.ListenView = ListenView;
