/* Beginner-Friendly "How to Use" Help Page */

const HelpView = {
  template: `
    <div>
      <div class="mb-4">
        <h2 class="mb-1">How to Use ExamForge</h2>
        <p class="text-muted mb-0">A simple 4-step guide to turning any question PDF into a timed mock test.</p>
      </div>

      <div class="row g-3">
        <div class="col-md-6">
          <div class="ef-card h-100">
            <div class="d-flex align-items-center gap-2 mb-2">
              <span class="badge ef-badge-accent fs-6">1</span>
              <h5 class="mb-0">Upload Your Question PDF</h5>
            </div>
            <p class="small text-muted mb-0">
              Open <strong>Take Test</strong>, pick <strong>1 Hour</strong>, <strong>2 Hour</strong>, or <strong>3 Hour</strong>, and tap or drag your PDF file. ExamForge reads the questions automatically and shows them side-by-side with the original PDF page so you can fix anything before starting.
            </p>
          </div>
        </div>

        <div class="col-md-6">
          <div class="ef-card h-100">
            <div class="d-flex align-items-center gap-2 mb-2">
              <span class="badge ef-badge-accent fs-6">2</span>
              <h5 class="mb-0">Take the Timed Test</h5>
            </div>
            <p class="small text-muted mb-0">
              Tap an option card to answer, or mark tricky questions for later review. Your progress saves automatically every 5 seconds. The timer runs until time is up and then moves your test to <strong>Answers &amp; Solutions</strong>.
            </p>
          </div>
        </div>

        <div class="col-md-6">
          <div class="ef-card h-100">
            <div class="d-flex align-items-center gap-2 mb-2">
              <span class="badge ef-badge-accent fs-6">3</span>
              <h5 class="mb-0">Check Answers &amp; Solutions</h5>
            </div>
            <p class="small text-muted mb-0">
              Open <strong>Answers &amp; Solutions</strong> after your test finishes. Upload the Answer Key PDF (or tap the Manual Key Grid) and Solutions PDF to see your score, explanations, and add personal notes.
            </p>
          </div>
        </div>

        <div class="col-md-6">
          <div class="ef-card h-100">
            <div class="d-flex align-items-center gap-2 mb-2">
              <span class="badge ef-badge-accent fs-6">4</span>
              <h5 class="mb-0">Master Your Mistakes</h5>
            </div>
            <p class="small text-muted mb-0">
              Every wrong or skipped question goes automatically into <strong>Error Analysis</strong>. Tag why you missed it, use <strong>Retry Mode</strong> to practice only your mistakes, or export a clean printable PDF.
            </p>
          </div>
        </div>
      </div>
    </div>
  `,
};

