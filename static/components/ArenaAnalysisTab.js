/* My Arena — Part 5: Lazy Deep Analysis (10 Okabe-Ito Chart.js charts + Table fallback), Progress Card, Insights, Achievements & Report PDF */

const OKABE_ITO = ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#F0E442", "#332288"];

const ArenaAnalysisTab = {
  props: {
    userId: { type: [Number, String], default: null },
  },
  template: `
    <div id="arenaAnalysisTab">
      <!-- Header & Controls -->
      <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
        <div>
          <h2 class="h5 fw-bold mb-0"><i class="bi bi-graph-up-arrow text-primary me-2" aria-hidden="true"></i>Deep Analysis &amp; Progress Card</h2>
          <p class="small text-muted mb-0">Private performance analytics, time allocation, habits, and exam score correlation.</p>
        </div>
        <div class="d-flex flex-wrap align-items-center gap-2">
          <div class="btn-group btn-group-sm" role="group" aria-label="Analytics time range">
            <button
              v-for="d in [7, 30, 90]"
              :key="'rng-' + d"
              type="button"
              class="btn ef-touch-target"
              :class="days === d ? 'btn-primary' : 'btn-outline-secondary'"
              @click="changeDays(d)"
            >{{ d }}d</button>
          </div>
          <button type="button" class="btn btn-outline-secondary btn-sm ef-touch-target" @click="toggleAllTables">
            <i class="bi bi-table me-1" aria-hidden="true"></i>{{ allTables ? 'Chart View' : 'Accessible Tables' }}
          </button>
          <button type="button" class="btn btn-outline-primary btn-sm ef-touch-target" @click="copyProgressSummary" :disabled="!analytics">
            <i class="bi bi-clipboard-check me-1" aria-hidden="true"></i>Copy Summary
          </button>
          <button type="button" class="btn btn-ef-primary btn-sm ef-touch-target" @click="downloadProgressReportPdf" :disabled="!analytics">
            <i class="bi bi-file-earmark-pdf me-1" aria-hidden="true"></i>Download Progress Report PDF
          </button>
        </div>
      </div>

      <div v-if="loading" class="ef-card p-4">
        <ef-skeleton :lines="5" height="20px" />
      </div>

      <template v-else-if="analytics">
        <!-- PRINTABLE PROGRESS CARD -->
        <section id="arenaProgressCard" class="ef-card p-3 p-md-4 mb-4" aria-label="Student Progress Card">
          <div class="row g-3 align-items-center">
            <div class="col-12 col-md-auto d-flex justify-content-center">
              <div class="position-relative d-inline-flex align-items-center justify-content-center" style="width: 120px; height: 120px;">
                <svg width="120" height="120" viewBox="0 0 120 120" role="img" :aria-label="'Task completion ' + analytics.kpis.completion_pct + ' percent'">
                  <circle cx="60" cy="60" r="50" fill="none" stroke="rgba(148,163,184,0.28)" stroke-width="10" />
                  <circle
                    cx="60"
                    cy="60"
                    r="50"
                    fill="none"
                    stroke="#0072B2"
                    stroke-width="10"
                    stroke-linecap="round"
                    stroke-dasharray="314.16"
                    :stroke-dashoffset="ringDashOffset"
                    transform="rotate(-90 60 60)"
                  />
                </svg>
                <div class="position-absolute text-center">
                  <div class="h5 fw-bold mb-0 ef-mono ef-tabular">{{ analytics.kpis.completion_pct }}%</div>
                  <div class="ef-text-secondary">Tasks</div>
                </div>
              </div>
            </div>
            <div class="col">
              <div class="d-flex flex-wrap justify-content-between align-items-baseline gap-2 mb-2">
                <h3 class="h6 fw-bold mb-0">Progress Card ({{ analytics.range.start }} to {{ analytics.range.end }})</h3>
                <span class="badge ef-badge-accent"><i class="bi bi-fire me-1" aria-hidden="true"></i>{{ analytics.kpis.streak_days }}d Streak</span>
              </div>
              <div class="row g-2">
                <div class="col-6 col-sm-4 col-lg-2">
                  <div class="border rounded p-2 text-center bg-body-tertiary">
                    <div class="h5 fw-bold mb-0 ef-mono">{{ analytics.kpis.total_focus_hours }}h</div>
                    <div class="small text-body-secondary">Focus Time</div>
                  </div>
                </div>
                <div class="col-6 col-sm-4 col-lg-2">
                  <div class="border rounded p-2 text-center bg-body-tertiary">
                    <div class="h5 fw-bold mb-0 ef-mono">{{ analytics.kpis.tasks_done }}/{{ analytics.kpis.tasks_total }}</div>
                    <div class="small text-body-secondary">Tasks Done</div>
                  </div>
                </div>
                <div class="col-6 col-sm-4 col-lg-2">
                  <div class="border rounded p-2 text-center bg-body-tertiary">
                    <div class="h5 fw-bold mb-0 ef-mono">{{ analytics.kpis.tests_in_window }}</div>
                    <div class="small text-body-secondary">Tests Taken</div>
                  </div>
                </div>
                <div class="col-6 col-sm-4 col-lg-2">
                  <div class="border rounded p-2 text-center bg-body-tertiary">
                    <div class="h5 fw-bold mb-0 ef-mono">{{ analytics.kpis.notes_count }}</div>
                    <div class="small text-body-secondary">Quick Notes</div>
                  </div>
                </div>
                <div class="col-6 col-sm-4 col-lg-2">
                  <div class="border rounded p-2 text-center bg-body-tertiary">
                    <div class="h5 fw-bold mb-0 ef-mono">{{ analytics.kpis.affirmation_repeats }}</div>
                    <div class="small text-body-secondary">Affirmations</div>
                  </div>
                </div>
                <div class="col-6 col-sm-4 col-lg-2">
                  <div class="border rounded p-2 text-center bg-body-tertiary">
                    <div class="h5 fw-bold mb-0 ef-mono">{{ unlockedCount }}/{{ (analytics.achievements || []).length }}</div>
                    <div class="small text-body-secondary">Milestones</div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        <!-- INSIGHTS CARDS -->
        <section aria-label="Rule-based study insights" class="mb-4">
          <h3 class="h6 fw-bold mb-2">Smart Insights</h3>
          <div class="row g-2">
            <div v-for="(ins, idx) in (analytics.insights || [])" :key="'ins-' + idx" class="col-12 col-md-4">
              <div class="ef-card p-3 h-100 border-start border-4" :class="insightBorderClass(ins.type)">
                <div class="fw-bold small mb-1">{{ ins.title }}</div>
                <div class="small text-muted">{{ ins.text }}</div>
              </div>
            </div>
          </div>
        </section>

        <!-- 10 CHART.JS VISUALIZATIONS (LAZY VIA INTERSECTIONOBSERVER + ACCESSIBLE TABLE FALLBACK) -->
        <section aria-label="Analytics charts grid" class="mb-4">
          <h3 class="h6 fw-bold mb-2">Performance Charts ({{ days }} Days)</h3>
          <div class="row g-3">
            <div v-for="c in chartSpecs" :key="c.id" class="col-12 col-lg-6">
              <div
                class="ef-card p-3 h-100"
                :data-chart-id="c.id"
                :ref="(el) => registerCardEl(c.id, el)"
              >
                <div class="d-flex justify-content-between align-items-center gap-2 mb-2">
                  <h4 class="h6 fw-semibold mb-0">{{ c.title }}</h4>
                  <button
                    type="button"
                    class="btn btn-outline-secondary btn-sm py-0 px-2"
                    @click="toggleCardTable(c.id)"
                  >{{ isTableMode(c.id) ? 'Chart' : 'Table' }}</button>
                </div>

                <!-- Accessible Data Table Fallback -->
                <div v-if="isTableMode(c.id)" class="table-responsive" style="max-height: 240px;">
                  <table class="table table-sm table-striped small mb-0">
                    <thead>
                      <tr>
                        <th v-for="col in c.tableCols" :key="col" scope="col">{{ col }}</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr v-if="c.tableRows.length === 0">
                        <td :colspan="c.tableCols.length" class="text-muted text-center">No data logged in this range yet.</td>
                      </tr>
                      <tr v-for="(row, rIdx) in c.tableRows" :key="rIdx">
                        <td v-for="(cell, cIdx) in row" :key="cIdx">{{ cell }}</td>
                      </tr>
                    </tbody>
                  </table>
                </div>

                <!-- Chart.js Canvas -->
                <div v-else style="position: relative; height: 230px;">
                  <canvas
                    :ref="(el) => registerCanvasEl(c.id, el)"
                    :aria-label="c.title + ' chart'"
                    role="img"
                  ></canvas>
                </div>
              </div>
            </div>
          </div>
        </section>

        <!-- PRIVATE ACHIEVEMENTS GRID (OWNER-ONLY, NO LEADERBOARDS) -->
        <section aria-label="Private study achievements">
          <div class="d-flex justify-content-between align-items-center mb-2">
            <h3 class="h6 fw-bold mb-0">Personal Achievements (Private)</h3>
            <span class="small text-muted">Earned automatically from your own consistency</span>
          </div>
          <div class="row g-2">
            <div v-for="ach in (analytics.achievements || [])" :key="ach.code" class="col-6 col-md-4 col-lg-3">
              <div class="ef-card p-2 h-100" :class="ach.unlocked ? 'border-success' : 'bg-body-tertiary'">
                <div class="d-flex align-items-center gap-2">
                  <i class="bi fs-4" :class="[ach.icon || 'bi-award', ach.unlocked ? 'text-success' : 'text-body-secondary']" aria-hidden="true"></i>
                  <div>
                    <div class="small fw-bold">{{ ach.title }}</div>
                    <div class="small text-body-secondary">{{ ach.description }}</div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>
      </template>
    </div>
  `,
  setup() {
    const { ref, reactive, computed, nextTick, onMounted, onUnmounted } = Vue;

    const days = ref(30);
    const loading = ref(true);
    const analytics = ref(null);
    const allTables = ref(false);
    const cardTableOverrides = reactive({});

    const cardEls = new Map();
    const canvasEls = new Map();
    const chartInstances = new Map();
    const renderedIds = new Set();
    let observer = null;

    const ringDashOffset = computed(() => {
      const pct = Math.min(100, Math.max(0, Number(analytics.value?.kpis?.completion_pct || 0)));
      return Number((314.16 * (1 - pct / 100)).toFixed(2));
    });

    const unlockedCount = computed(() => {
      return (analytics.value?.achievements || []).filter((a) => a.unlocked).length;
    });

    const chartSpecs = computed(() => {
      const a = analytics.value;
      if (!a) return [];
      const daily = a.daily_series || [];
      const subjs = a.subject_focus || [];
      const hours = a.hourly_focus || [];
      const mix = a.source_mix || [];
      const estAct = a.est_vs_actual || [];
      const mastery = a.topic_mastery || {};
      const masteryLabels = [
        ["not_started", "Not Started"],
        ["in_progress", "In Progress"],
        ["mastered", "Mastered"],
        ["needs_review", "Needs Review"],
      ];

      return [
        {
          id: "focus_time",
          title: "1. Focus Minutes Over Time",
          tableCols: ["Date", "Focus (min)"],
          tableRows: daily.filter((d) => d.focus_min > 0).map((d) => [d.date, d.focus_min]),
          buildConfig: () => ({
            type: "bar",
            data: {
              labels: daily.map((d) => d.date.slice(5)),
              datasets: [{ label: "Focus (min)", data: daily.map((d) => d.focus_min), backgroundColor: OKABE_ITO[0] }],
            },
            options: { responsive: true, maintainAspectRatio: false },
          }),
        },
        {
          id: "task_trend",
          title: "2. Task Completion Trend",
          tableCols: ["Date", "Done", "Planned"],
          tableRows: daily.filter((d) => d.tasks_total > 0).map((d) => [d.date, d.tasks_done, d.tasks_total]),
          buildConfig: () => ({
            type: "bar",
            data: {
              labels: daily.map((d) => d.date.slice(5)),
              datasets: [
                { label: "Done", data: daily.map((d) => d.tasks_done), backgroundColor: OKABE_ITO[2] },
                { label: "Planned", data: daily.map((d) => d.tasks_total), backgroundColor: OKABE_ITO[5] },
              ],
            },
            options: { responsive: true, maintainAspectRatio: false },
          }),
        },
        {
          id: "subject_dist",
          title: "3. Subject Focus Distribution",
          tableCols: ["Subject", "Minutes"],
          tableRows: subjs.map((s) => [s.subject, s.minutes]),
          buildConfig: () => ({
            type: "doughnut",
            data: {
              labels: subjs.length ? subjs.map((s) => s.subject) : ["No Logs Yet"],
              datasets: [{ data: subjs.length ? subjs.map((s) => s.minutes) : [1], backgroundColor: OKABE_ITO }],
            },
            options: { responsive: true, maintainAspectRatio: false },
          }),
        },
        {
          id: "subject_acc",
          title: "4. Subject Focus vs Test Accuracy (%)",
          tableCols: ["Subject", "Focus (min)", "Accuracy %"],
          tableRows: subjs.map((s) => [s.subject, s.minutes, s.accuracy_pct ?? "—"]),
          buildConfig: () => ({
            type: "bar",
            data: {
              labels: subjs.length ? subjs.map((s) => s.subject) : ["No Subjects"],
              datasets: [
                { label: "Focus (min)", data: subjs.map((s) => s.minutes), backgroundColor: OKABE_ITO[0] },
                { label: "Accuracy %", data: subjs.map((s) => s.accuracy_pct || 0), backgroundColor: OKABE_ITO[1] },
              ],
            },
            options: { responsive: true, maintainAspectRatio: false },
          }),
        },
        {
          id: "peak_hour",
          title: "5. Peak Focus Hour of Day",
          tableCols: ["Hour", "Focus (min)"],
          tableRows: hours.filter((h) => h.minutes > 0).map((h) => [h.hour, h.minutes]),
          buildConfig: () => ({
            type: "bar",
            data: {
              labels: hours.map((h) => h.hour.slice(0, 2)),
              datasets: [{ label: "Minutes", data: hours.map((h) => h.minutes), backgroundColor: OKABE_ITO[4] }],
            },
            options: { responsive: true, maintainAspectRatio: false },
          }),
        },
        {
          id: "topic_mastery",
          title: "6. Topic Mastery Breakdown",
          tableCols: ["Status", "Topics"],
          tableRows: masteryLabels.map(([k, lbl]) => [lbl, Number(mastery[k] || 0)]),
          buildConfig: () => ({
            type: "doughnut",
            data: {
              labels: masteryLabels.map(([, lbl]) => lbl),
              datasets: [{
                data: masteryLabels.map(([k]) => Number(mastery[k] || 0)),
                backgroundColor: [OKABE_ITO[5], OKABE_ITO[1], OKABE_ITO[2], OKABE_ITO[3]],
              }],
            },
            options: { responsive: true, maintainAspectRatio: false },
          }),
        },
        {
          id: "est_vs_actual",
          title: "7. Planned vs Actual Minutes",
          tableCols: ["Task", "Planned (m)", "Actual (m)"],
          tableRows: estAct.map((x) => [x.title, x.est, x.actual]),
          buildConfig: () => ({
            type: "bar",
            data: {
              labels: estAct.length ? estAct.map((x) => x.title) : ["No timed tasks yet"],
              datasets: [
                { label: "Planned (m)", data: estAct.map((x) => x.est), backgroundColor: OKABE_ITO[5] },
                { label: "Actual (m)", data: estAct.map((x) => x.actual), backgroundColor: OKABE_ITO[3] },
              ],
            },
            options: { responsive: true, maintainAspectRatio: false },
          }),
        },
        {
          id: "mood_energy",
          title: "8. Mood & Energy Over Time",
          tableCols: ["Date", "Mood (1-5)", "Energy (1-5)"],
          tableRows: daily.filter((d) => d.mood != null || d.energy != null).map((d) => [d.date, d.mood ?? "—", d.energy ?? "—"]),
          buildConfig: () => ({
            type: "line",
            data: {
              labels: daily.map((d) => d.date.slice(5)),
              datasets: [
                { label: "Mood", data: daily.map((d) => d.mood), borderColor: OKABE_ITO[0], spanGaps: true, tension: 0.25 },
                { label: "Energy", data: daily.map((d) => d.energy), borderColor: OKABE_ITO[2], spanGaps: true, tension: 0.25 },
              ],
            },
            options: { responsive: true, maintainAspectRatio: false, scales: { y: { min: 1, max: 5 } } },
          }),
        },
        {
          id: "source_mix",
          title: "9. Study Source Mix",
          tableCols: ["Source", "Minutes"],
          tableRows: mix.map((m) => [m.source, m.minutes]),
          buildConfig: () => ({
            type: "doughnut",
            data: {
              labels: mix.length ? mix.map((m) => m.source) : ["No Logs Yet"],
              datasets: [{ data: mix.length ? mix.map((m) => m.minutes) : [1], backgroundColor: [OKABE_ITO[0], OKABE_ITO[1], OKABE_ITO[2], OKABE_ITO[4]] }],
            },
            options: { responsive: true, maintainAspectRatio: false },
          }),
        },
        {
          id: "focus_vs_score",
          title: "10. Study Focus vs Exam Score Trend",
          tableCols: ["Date", "Focus (min)", "Exam Score %"],
          tableRows: daily.filter((d) => d.focus_min > 0 || d.exam_score_pct != null).map((d) => [d.date, d.focus_min, d.exam_score_pct ?? "—"]),
          buildConfig: () => ({
            type: "line",
            data: {
              labels: daily.map((d) => d.date.slice(5)),
              datasets: [
                { label: "Focus (min)", data: daily.map((d) => d.focus_min), borderColor: OKABE_ITO[0], yAxisID: "y", tension: 0.25 },
                { label: "Exam Score %", data: daily.map((d) => d.exam_score_pct), borderColor: OKABE_ITO[3], yAxisID: "y1", spanGaps: true, tension: 0.25 },
              ],
            },
            options: {
              responsive: true,
              maintainAspectRatio: false,
              scales: {
                y: { type: "linear", position: "left", beginAtZero: true },
                y1: { type: "linear", position: "right", min: 0, max: 100, grid: { drawOnChartArea: false } },
              },
            },
          }),
        },
      ];
    });

    function insightBorderClass(t) {
      if (t === "success") return "border-success";
      if (t === "warning") return "border-warning";
      if (t === "primary") return "border-primary";
      return "border-info";
    }

    function isTableMode(id) {
      return id in cardTableOverrides ? cardTableOverrides[id] : allTables.value;
    }

    function destroyChart(id) {
      const ch = chartInstances.get(id);
      if (ch && typeof ch.destroy === "function") ch.destroy();
      chartInstances.delete(id);
      renderedIds.delete(id);
    }

    function destroyAllCharts() {
      for (const id of Array.from(chartInstances.keys())) {
        destroyChart(id);
      }
      renderedIds.clear();
    }

    function renderChartById(id) {
      if (isTableMode(id) || renderedIds.has(id)) return;
      const canvas = canvasEls.get(id);
      const spec = chartSpecs.value.find((c) => c.id === id);
      if (!canvas || !spec || typeof window === "undefined" || !window.Chart) return;
      destroyChart(id);
      const ch = new window.Chart(canvas, spec.buildConfig());
      chartInstances.set(id, ch);
      renderedIds.add(id);
    }

    function registerCardEl(id, el) {
      if (el) {
        cardEls.set(id, el);
        if (observer) observer.observe(el);
      } else {
        cardEls.delete(id);
      }
    }

    function registerCanvasEl(id, el) {
      if (el) {
        canvasEls.set(id, el);
      } else {
        destroyChart(id);
        canvasEls.delete(id);
      }
    }

    async function toggleCardTable(id) {
      const next = !isTableMode(id);
      cardTableOverrides[id] = next;
      if (next) {
        destroyChart(id);
      } else {
        await nextTick();
        renderChartById(id);
      }
    }

    async function toggleAllTables() {
      allTables.value = !allTables.value;
      for (const k of Object.keys(cardTableOverrides)) delete cardTableOverrides[k];
      if (allTables.value) {
        destroyAllCharts();
      } else {
        await nextTick();
        observeAndRenderVisible();
      }
    }

    function observeAndRenderVisible() {
      if (typeof IntersectionObserver !== "undefined") {
        if (observer) observer.disconnect();
        observer = new IntersectionObserver(
          (entries) => {
            for (const entry of entries) {
              if (entry.isIntersecting) {
                const cid = entry.target.getAttribute("data-chart-id");
                if (cid) renderChartById(cid);
              }
            }
          },
          { rootMargin: "120px" }
        );
        for (const el of cardEls.values()) observer.observe(el);
      } else {
        for (const spec of chartSpecs.value) renderChartById(spec.id);
      }
    }

    async function loadAnalytics(nextDays) {
      loading.value = true;
      destroyAllCharts();
      try {
        await EfVendor.ensureChartJs();
        const d = await api.get(`/api/arena/analytics?days=${nextDays}`);
        analytics.value = d;
        loading.value = false;
        await nextTick();
        observeAndRenderVisible();
      } catch (e) {
        loading.value = false;
        store.toast(e.message || "Could not load Arena analytics", "danger");
      }
    }

    function changeDays(d) {
      if (days.value === d) return;
      days.value = d;
      loadAnalytics(d);
    }

    function buildSummaryMarkdown() {
      const a = analytics.value;
      if (!a) return "";
      const k = a.kpis;
      const lines = [
        `# My Arena Progress Report (${a.range.start} to ${a.range.end})`,
        "",
        `- **Focus Time:** ${k.total_focus_hours}h (${k.total_focus_minutes} min)`,
        `- **Tasks Completed:** ${k.tasks_done}/${k.tasks_total} (${k.completion_pct}%)`,
        `- **Current Streak:** ${k.streak_days} days`,
        `- **Tests Taken:** ${k.tests_in_window}`,
        `- **Quick Notes:** ${k.notes_count}`,
        `- **Affirmation Repeats:** ${k.affirmation_repeats}`,
        "",
        "## Subject Focus",
      ];
      if ((a.subject_focus || []).length) {
        lines.push("| Subject | Focus (min) | Test Accuracy |", "| --- | ---: | ---: |");
        for (const s of a.subject_focus) {
          lines.push(`| ${s.subject} | ${s.minutes} | ${s.accuracy_pct != null ? s.accuracy_pct + "%" : "—"} |`);
        }
      } else {
        lines.push("_No subject study logs yet._");
      }
      lines.push("", "## Smart Insights");
      for (const ins of a.insights || []) {
        lines.push(`- **${ins.title}:** ${ins.text}`);
      }
      const unlocked = (a.achievements || []).filter((x) => x.unlocked);
      if (unlocked.length) {
        lines.push("", "## Achievements Earned");
        for (const ach of unlocked) lines.push(`- **${ach.title}** — ${ach.description}`);
      }
      return lines.join("\n") + "\n";
    }

    async function copyProgressSummary() {
      const md = buildSummaryMarkdown();
      if (!md) return;
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(md);
        } else {
          throw new Error("Clipboard API unavailable");
        }
        store.toast("Progress summary copied to clipboard!", "success");
      } catch (_) {
        store.toast("Copy unavailable in this browser context; try Download Progress Report PDF.", "info");
      }
    }

    async function downloadProgressReportPdf() {
      const md = buildSummaryMarkdown();
      if (!md) return;
      try {
        await Promise.all([
          EfVendor.ensureScript("/static/js/notes_pipeline.js"),
          EfVendor.ensureMarkdown(),
        ]);
        const NP = window.NotesPipeline || window.EfNotesPipeline;
        if (!NP) throw new Error("Print pipeline unavailable.");
        const rendered = NP.renderMarkdownToCleanHtml(md, {
          marked: window.marked,
          DOMPurify: window.DOMPurify,
          katex: window.katex,
        });
        const docHtml = NP.buildPrintHtmlDocument({
          title: `My Arena Progress Report (${days.value}d)`,
          dateLabel: `${analytics.value.range.start} to ${analytics.value.range.end}`,
          palette: "navy",
          density: "medium",
          contentHtml: rendered.html,
          origin: window.location.origin,
          includeInteractiveToolbar: false,
        });
        const iframe = document.createElement("iframe");
        iframe.setAttribute("title", "Arena Progress Report Print Frame");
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
        store.toast(e.message || "Could not prepare progress report PDF", "danger");
      }
    }

    onMounted(() => {
      loadAnalytics(days.value);
    });

    onUnmounted(() => {
      if (observer) {
        observer.disconnect();
        observer = null;
      }
      destroyAllCharts();
    });

    return {
      days,
      loading,
      analytics,
      allTables,
      ringDashOffset,
      unlockedCount,
      chartSpecs,
      insightBorderClass,
      isTableMode,
      registerCardEl,
      registerCanvasEl,
      toggleCardTable,
      toggleAllTables,
      changeDays,
      copyProgressSummary,
      downloadProgressReportPdf,
    };
  },
};
if (typeof window !== "undefined") window.ArenaAnalysisTab = ArenaAnalysisTab;
