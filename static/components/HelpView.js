/* Beginner-Friendly "How to Use" Help Page */

const HelpView = {
  template: `
    <div>
      <ef-page-header
        title="How to Use ExamForge"
        description="A calm 4-step guide from PDF or Markdown upload to mastering every mistake."
        help-tip="Use the search bar below to jump straight to Format V1.1/V1.2, My Arena, or Notes -> PDF tips."
      />

      <div class="mb-3">
        <label for="helpSearchInput" class="visually-hidden">Search help topics</label>
        <input
          id="helpSearchInput"
          type="search"
          v-model.trim="helpQuery"
          class="form-control ef-touch-target"
          placeholder="Search help topics (e.g. LaTeX, My Arena, Notes, Format V1.1)..."
        />
      </div>

      <div class="row g-3" v-if="matchesHelp('upload pdf take test timed mock solutions answers errors mistakes retry')">
        <div class="col-md-6" v-if="matchesHelp('upload pdf take test markdown 1 hour 2 hour 3 hour')">
          <div class="ef-card h-100">
            <div class="d-flex align-items-center gap-2 mb-2">
              <span class="badge ef-badge-accent fs-6">1</span>
              <h2 class="h5 mb-0">Upload Your Question PDF</h2>
            </div>
            <p class="small text-muted mb-0">
              Open <strong>Take Test</strong>, pick <strong>1 Hour</strong>, <strong>2 Hour</strong>, or <strong>3 Hour</strong>, and tap or drag your PDF file. ExamForge reads the questions automatically and shows them side-by-side with the original PDF page so you can fix anything before starting.
            </p>
          </div>
        </div>

        <div class="col-md-6" v-if="matchesHelp('take timed test timer review autosave')">
          <div class="ef-card h-100">
            <div class="d-flex align-items-center gap-2 mb-2">
              <span class="badge ef-badge-accent fs-6">2</span>
              <h2 class="h5 mb-0">Take the Timed Test</h2>
            </div>
            <p class="small text-muted mb-0">
              Tap an option card to answer, or mark tricky questions for later review. Your progress saves automatically every 5 seconds. The timer runs until time is up and then moves your test to <strong>Answers &amp; Solutions</strong>.
            </p>
          </div>
        </div>

        <div class="col-md-6" v-if="matchesHelp('check answers solutions key pdf manual grid')">
          <div class="ef-card h-100">
            <div class="d-flex align-items-center gap-2 mb-2">
              <span class="badge ef-badge-accent fs-6">3</span>
              <h2 class="h5 mb-0">Check Answers &amp; Solutions</h2>
            </div>
            <p class="small text-muted mb-0">
              Browse tests chronologically in <strong>Answers &amp; Solutions</strong>, click any exam card to review Wrong/Skipped/Starred tabs, or open <strong>Day summary</strong> to revisit rules, takeaways, and day notes.
            </p>
          </div>
        </div>

        <div class="col-md-6" v-if="matchesHelp('master mistakes error analysis retry mode spaced repetition calendar timeline day summary takeaways')">
          <div class="ef-card h-100">
            <div class="d-flex align-items-center gap-2 mb-2">
              <span class="badge ef-badge-accent fs-6">4</span>
              <h2 class="h5 mb-0">Master Your Mistakes</h2>
            </div>
            <p class="small text-muted mb-0">
              Wrong and starred questions appear by day in <strong>Error Analysis</strong> (skipped questions stay excluded from takeaways). Open any day&apos;s summary (or press <kbd>G</kbd> then <kbd>D</kbd> to jump to a date), edit or pin takeaways, run 2-minute flashcard reviews, and export clean PDFs.
            </p>
          </div>
        </div>
      </div>

      <div class="ef-card mt-4" id="dayReviewHelpCard" v-if="matchesHelp('day summary takeaways notes jump date search privacy admin stars')">
        <div class="d-flex flex-wrap justify-content-between align-items-start gap-3">
          <div>
            <h2 class="h5 mb-1"><i class="bi bi-calendar2-check me-2 text-primary" aria-hidden="true"></i>Date-Wise Review, Takeaways &amp; Privacy</h2>
            <ul class="small text-muted mb-0 ps-3">
              <li><strong>Jump to date:</strong> Click the calendar button in the top bar or press <kbd>G</kbd> then <kbd>D</kbd> to open any date&apos;s Day Summary, Exams, and synced Day Notes.</li>
              <li><strong>Global Search (<kbd>/</kbd>):</strong> Finds questions, personal notes, rule takeaways, and day notes — click a takeaway or day note result to jump straight to that day.</li>
              <li><strong>Owner-Only Privacy:</strong> Your takeaways, day notes, starred questions, and My Arena entries belong strictly to your account and never appear in any admin view or admin export.</li>
            </ul>
          </div>
        </div>
      </div>

      <div class="ef-card mt-4" id="formatTemplateHelpCard" v-if="matchesHelp('structured pdf template ai prompt format v1.1 v1.2 mcq msq tita numerical markdown di verbal grammar')">
        <div class="d-flex flex-wrap justify-content-between align-items-start gap-3">
          <div>
            <h2 class="h5 mb-1"><i class="bi bi-file-earmark-richtext me-2" aria-hidden="true"></i>Structured PDF &amp; Markdown AI Prompts (Format V1.1 &amp; V1.2)</h2>
            <p class="small text-muted mb-2">
              Generating a question paper with ChatGPT, Claude, or Gemini? Use the <strong>PDF Format V1.1</strong> or <strong>Markdown Format V1.2</strong> prompt below so your paper includes clean tags and blocks for Single/Multi MCQ, Assertion-Reason, Match Following, Grammar underlines &amp; blanks (PYQ year/source), Verbal passages &amp; DM caselets, DI tables &amp; interactive charts, TITA tuples/matrices/tolerance/SigFigs, Written Rubric answers, Keys, and Solutions.
            </p>
            <p class="small text-muted mb-0">
              You can also upload the downloaded sample PDF directly under <strong>Take Test</strong> to preview every question type end-to-end.
            </p>
          </div>
          <div class="d-flex flex-wrap gap-2">
            <a
              id="helpDownloadSamplePdfBtn"
              class="btn btn-ef-primary btn-sm"
              href="/api/import/sample-pdf"
              download="ExamForge_Sample_V1_1_All_Types.pdf"
            >
              <i class="bi bi-download me-1" aria-hidden="true"></i>Download Sample PDF (V1.1)
            </a>
            <a
              id="helpDownloadAiPromptBtn"
              class="btn btn-outline-secondary btn-sm"
              href="/api/import/generator-prompt"
              download="ExamForge_AI_Formatter_Prompt_V1_1.txt"
            >
              <i class="bi bi-robot me-1" aria-hidden="true"></i>Download AI Prompt
            </a>
            <button
              type="button"
              id="helpCopyAiPromptBtn"
              class="btn btn-outline-secondary btn-sm"
              @click="copyAiPrompt"
              :disabled="copying"
            >
              <i class="bi bi-clipboard me-1" aria-hidden="true"></i>{{ copying ? 'Copying...' : 'Copy AI Prompt' }}
            </button>
            <a
              id="helpDownloadV12PromptBtn"
              class="btn btn-outline-secondary btn-sm"
              href="/api/import/generator-prompt-v1-2"
              download="ExamForge_AI_Formatter_Prompt_V1_2_STEM.txt"
            >
              <i class="bi bi-markdown me-1" aria-hidden="true"></i>Download V1.2 Prompt
            </a>
            <button
              type="button"
              id="helpCopyV12PromptBtn"
              class="btn btn-outline-secondary btn-sm"
              @click="copyV12Prompt"
              :disabled="copying"
            >
              <i class="bi bi-clipboard-check me-1" aria-hidden="true"></i>Copy V1.2 Prompt
            </button>
          </div>
        </div>
      </div>

      <div class="ef-card mt-4" id="notesPdfHelpCard" v-if="matchesHelp('notes pdf markdown katex mermaid callouts drafts')">
        <div class="d-flex flex-wrap justify-content-between align-items-start gap-3">
          <div>
            <h2 class="h5 mb-1"><i class="bi bi-file-earmark-pdf me-2 text-danger" aria-hidden="true"></i>Notes -&gt; PDF Studio</h2>
            <p class="small text-muted mb-2">
              Turn messy LLM, PDF-OCR, or Markdown study notes into crisp, print-ready A4 or Letter PDFs. Paste or upload <code>.md</code>, <code>.markdown</code>, or <code>.txt</code> notes (up to 2 MB), pick a color palette, 1-column or 2-column density, and export via an isolated print view.
            </p>
            <ul class="small text-muted mb-0 ps-3">
              <li>Supports KaTeX math (<code>$...$</code> / <code>$$...$$</code> with Pandoc currency safety), syntax-highlighted code blocks, GFM tables, Mermaid diagrams, task checklists, highlights (<code>==term==</code>), and page breaks (<code>&lt;!-- pagebreak --&gt;</code>, <code>\\pagebreak</code>).</li>
              <li>Callout cards work via <code>&gt; [!NOTE]</code>, <code>&gt; [!TIP]</code>, <code>&gt; [!WARNING]</code>, or <code>&gt; [FORMULA]</code>.</li>
              <li>Drafts save automatically on your device (up to 50 drafts per user); use <strong>Drafts JSON -&gt; Export all drafts</strong> for off-device backups.</li>
            </ul>
          </div>
          <router-link to="/notes-pdf" class="btn btn-outline-primary btn-sm" id="helpOpenNotesPdfBtn">
            <i class="bi bi-arrow-right-circle me-1" aria-hidden="true"></i>Open Notes -&gt; PDF
          </router-link>
        </div>
      </div>

      <div class="ef-card mt-4" id="listenHelpCard" v-if="matchesHelp('listen tts voice speech female male hindi pronunciation offline browser')">
        <div class="d-flex flex-wrap justify-content-between align-items-start gap-3">
          <div>
            <h2 class="h5 mb-1"><i class="bi bi-headphones me-2 text-primary" aria-hidden="true"></i>Listen (Text-to-Speech Study Audio)</h2>
            <p class="small text-muted mb-2">
              Listen to Markdown notes, speeches, Hinglish/Hindi/Telugu passages, LaTeX formulas, or daily takeaways directly in your browser using your device&apos;s Web Speech voices.
            </p>
            <ul class="small text-muted mb-0 ps-3">
              <li><strong>Offline voices only (ON by default)</strong> keeps spoken text completely on your device. Turn it off if you want cloud/Natural browser voices (text is then processed by your browser&apos;s speech provider).</li>
              <li>Use <strong>Study Voice - Female</strong> and <strong>Study Voice - Male</strong> with custom pitch, speed, pause length, sleep timer, and your editable <strong>Pronunciation dictionary</strong>.</li>
              <li>Why voices differ across devices: browsers only expose voices installed on your OS (phones may also pause speech when the screen locks, and browser Web Speech voices cannot be exported as WAV files).</li>
              <li>Troubleshooting voices? Open <strong>Listen -&gt; Advanced: all device voices -&gt; Copy device voice report</strong> and check the <a href="/static/vendor/" class="d-none">_</a><code>docs/TTS_DEVICE_MATRIX.md</code> test matrix.</li>
            </ul>
          </div>
          <router-link to="/listen" class="btn btn-outline-primary btn-sm" id="helpOpenListenBtn">
            <i class="bi bi-headphones me-1" aria-hidden="true"></i>Open Listen
          </router-link>
        </div>
      </div>
    </div>
  `,
  setup() {
    const { ref } = Vue;
    const copying = ref(false);
    const helpQuery = ref("");

    function matchesHelp(keywords) {
      const q = (helpQuery.value || "").toLowerCase().trim();
      if (!q) return true;
      return String(keywords || "").toLowerCase().includes(q);
    }

    async function copyAiPrompt() {
      copying.value = true;
      try {
        const res = await fetch("/api/import/generator-prompt", { credentials: "same-origin" });
        if (!res.ok) throw new Error("Failed to load prompt");
        const txt = await res.text();
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(txt);
        }
        store.toast("PDF Format V1.1 AI prompt copied to clipboard!", "success");
      } catch (err) {
        store.toast(err.message || "Could not copy prompt.", "error");
      } finally {
        copying.value = false;
      }
    }

    async function copyV12Prompt() {
      copying.value = true;
      try {
        const res = await fetch("/api/import/generator-prompt-v1-2", { credentials: "same-origin" });
        if (!res.ok) throw new Error("Failed to load V1.2 prompt");
        const txt = await res.text();
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(txt);
        }
        store.toast("Markdown Format V1.2 AI prompt copied to clipboard!", "success");
      } catch (err) {
        store.toast(err.message || "Could not copy prompt.", "error");
      } finally {
        copying.value = false;
      }
    }

    return { copying, copyAiPrompt, copyV12Prompt, helpQuery, matchesHelp };
  },
};
if (typeof window !== "undefined") window.HelpView = HelpView;

