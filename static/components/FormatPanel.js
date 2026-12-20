/* Format V1.2 Assistant & Live Checker Panel (<format-panel>) */

const FormatPanel = (() => {
  const SNIPPETS = [
    {
      id: "header",
      label: "Paper Header",
      code: "FORMAT: V1.2\nEXAM TITLE: ML & Deep Learning Practice\nEXAM TYPE: 1h\nMARKS PER CORRECT: 4\nNEGATIVE MARKING: 1\nSUBMIT UNLOCK: 0\n\n",
    },
    {
      id: "mcq",
      label: "MCQ",
      code: "## Machine Learning / Fundamentals\nQ1. Question stem with math $L(\\theta) = \\frac{1}{2}\\|y - \\hat{y}\\|^2$? {type=mcq difficulty=Medium tags=\"ml,loss\" year=2025}\nA) First option\nB) Second option\nC) Third option\nD) Fourth option\n\nS1. Answer: A. Brief explanation.\n\n",
    },
    {
      id: "msq",
      label: "Multi-Correct (MSQ)",
      code: "Q1. Which of the following regularizers reduce overfitting? {type=msq marks=4 negative=1 tags=\"regularization\"}\nA) L2 Weight Decay\nB) Dropout\nC) Increasing learning rate 100x\nD) Early stopping\n\nS1. Answer: A, B, D. Weight decay, dropout, and early stopping constrain capacity.\n\n",
    },
    {
      id: "tf",
      label: "True / False",
      code: "Q1. BatchNorm behaves identically during training and evaluation without running stats. {type=tf marks=2 negative=0}\nA) True\nB) False\n\nS1. Answer: B. Eval uses accumulated running mean and variance.\n\n",
    },
    {
      id: "fill",
      label: "Fill in Blank",
      code: "Q1. In a residual block, the shortcut adds _____ directly to the stacked _____ output. {type=fill_blank}\n\nS1. Answer: input ;; layer | residual\n\n",
    },
    {
      id: "grammar",
      label: "Grammar / PYQ",
      code: "## Verbal Ability / Grammar\nQ1. Identify whether the underlined segment contains an error: Neither the manager nor the analysts <u>was aware of</u> the missing _____ report. {type=mcq difficulty=Medium tags=\"grammar,subject-verb\" year=2024 source=\"SNAP 2024\"}\nA) were aware of\nB) was aware of (No correction needed)\nC) has been aware of\nD) are aware with\n\nS1. Answer: A. With 'Neither...nor', the verb agrees with the nearer plural subject 'analysts'.\n\n",
    },
    {
      id: "assertion",
      label: "Assertion-Reason",
      code: "Q1. Assertion (A): LayerNorm normalizes across features for each token independently. Reason (R): Sequence lengths vary across NLP mini-batches. {type=assertion_reason}\nA) Both A and R are true, and R is the correct explanation of A.\nB) Both A and R are true, but R is NOT the correct explanation of A.\nC) A is true, but R is false.\nD) A is false, but R is true.\n\nS1. Answer: A.\n\n",
    },
    {
      id: "matching",
      label: "Match Following",
      code: "Q1. Match the activation function to its property: (1) ReLU — (i) Zero for x < 0, (2) Softmax — (ii) Probability simplex, (3) Tanh — (iii) Zero-centered (-1, 1). {type=match_following}\nA) 1-i, 2-ii, 3-iii\nB) 1-ii, 2-i, 3-iii\nC) 1-iii, 2-ii, 3-i\nD) 1-i, 2-iii, 3-ii\n\nS1. Answer: A.\n\n",
    },
    {
      id: "short_written",
      label: "Short Written + Rubric",
      code: "Q1. Why is cross-entropy preferred over MSE for softmax classification? {type=short_answer marks=3 word_min=20 word_max=100}\nModel answer:\nCross-entropy pairs with softmax to yield a clean gradient $\\hat{y} - y$, avoiding the flat saturation plateaus of squared error.\nRubric:\n- Mentions sigmoid/softmax gradient saturation under MSE (2 marks) [keywords: gradient, saturation]\n- Notes linear $\\hat{y} - y$ gradient or convex log-likelihood objective (1 mark) [keywords: cross-entropy, log]\n\n",
    },
    {
      id: "tensor",
      label: "Tensor Shape",
      code: "Q2. Compute output shape after Conv2d(3, 16, 3, padding=1) on `(8, 3, 32, 32)`. {type=tita answer_kind=tuple}\n\nS2. Answer: (8, 16, 32, 32)\n\n",
    },
    {
      id: "matrix",
      label: "Matrix TITA",
      code: "Q3. Enter the 2x2 weight matrix row-wise: {type=tita answer_kind=matrix}\n\nS3. Answer: [[1, 0], [0, 1]]\n\n",
    },
    {
      id: "written",
      label: "Long Written + Rubric",
      code: "Q4. Derive and explain vanishing gradients in deep sigmoid networks. {type=long_answer marks=5 word_min=40 word_max=200}\nModel answer:\nSigmoid derivative $\\sigma'(z) = \\sigma(z)(1-\\sigma(z)) \\le 0.25$, so chaining many layers shrinks backprop gradients exponentially toward zero.\nRubric:\n- Identifies max derivative 0.25 of sigmoid (2 marks) [keywords: 0.25, derivative, sigmoid]\n- Explains chain-rule product attenuation across depth (2 marks) [keywords: chain, exponential, depth]\n- Mentions mitigation such as ReLU or residual connections (1 mark) [keywords: ReLU, residual]\n\n",
    },
    {
      id: "code",
      label: "Python Code Block",
      code: "```python\nimport torch\nx = torch.randn(4, 16)\nprint(x.shape)\n```\n\n",
    },
    {
      id: "chart",
      label: "Bar / Line Chart",
      code: "```chart\n{\"type\":\"bar\",\"title\":\"Quarterly Sales\",\"xLabel\":\"Quarter\",\"yLabel\":\"Units (hundreds)\",\"labels\":[\"Q1\",\"Q2\",\"Q3\",\"Q4\"],\"datasets\":[{\"label\":\"Store A\",\"data\":[40,55,60,45]},{\"label\":\"Store B\",\"data\":[35,50,45,70]}]}\n```\n\n",
    },
    {
      id: "di_pie",
      label: "DI Table + Pie Chart",
      code: ":::group 1-2 title=\"DI: Chocolate Distribution (Pie Chart)\"\nA pie chart shows how 350 chocolates are shared among five people.\n\n| Person | Share | Count |\n| :--- | :---: | :---: |\n| Ravi | 30% | 105 |\n| Ramesh | 25% | 87.5 |\n| Praful | 20% | 70 |\n| Vamshi | 15% | 52.5 |\n| Srujay | 10% | 35 |\n\n```chart\n{\"type\":\"pie\",\"title\":\"Chocolate Distribution (%)\",\"labels\":[\"Ravi\",\"Ramesh\",\"Praful\",\"Vamshi\",\"Srujay\"],\"datasets\":[{\"label\":\"Share (%)\",\"data\":[30,25,20,15,10]}]}\n```\n:::\nQ1. [Type: MCQ] [Subject: Data Interpretation] How many chocolates did Ramesh receive?\nA) 105\nB) 87.5\nC) 70\nD) 52.5\n\nS1. Answer: B. 25% of 350 = 87.5.\n\n",
    },
    {
      id: "confusion",
      label: "Confusion Matrix",
      code: "```confusion\n{\"title\":\"Classifier Matrix\",\"labels\":[\"Neg\",\"Pos\"],\"matrix\":[[45,5],[4,46]]}\n```\n\n",
    },
    {
      id: "graph",
      label: "GNN Graph",
      code: "```graph\n{\"directed\":true,\"layout\":\"layers\",\"caption\":\"GNN Message Passing\",\"nodes\":[{\"id\":\"x1\",\"label\":\"x1\",\"layer\":0},{\"id\":\"h1\",\"label\":\"h1\",\"layer\":1},{\"id\":\"y\",\"label\":\"y\",\"layer\":2}],\"edges\":[{\"from\":\"x1\",\"to\":\"h1\",\"weight\":\"0.8\"},{\"from\":\"h1\",\"to\":\"y\",\"weight\":\"1.1\"}]}\n```\n\n",
    },
    {
      id: "mermaid",
      label: "Mermaid Diagram",
      code: "```mermaid\nflowchart LR\nX[Input] --> H[Dense] --> Y[Softmax]\n```\n\n",
    },
    {
      id: "group",
      label: "Verbal Passage Group",
      code: ":::group 1-2 title=\"Verbal Passage: Key Theme\"\nWrite or paste the shared reading comprehension passage or Decision Making caselet here.\n:::\nQ1. [Type: Passage] [Subject: Verbal Ability] What is the main idea of the passage?\nA) First option\nB) Second option\nC) Third option\nD) Fourth option\n\nS1. Answer: A. Explain clearly.\n\n",
    },
    {
      id: "dm_group",
      label: "DM Caselet Group",
      code: ":::group 1-2 title=\"DM Caselet: Policy Choice\"\nDescribe the business or ethical dilemma shared across Q1–Q2 here.\n:::\nQ1. [Type: Passage] [Subject: Decision Making] Which action best balances stakeholder impact?\nA) Action A\nB) Action B\nC) Action C\nD) Action D\n\nS1. Answer: A.\n\n",
    },
  ];

  return {
    name: "FormatPanel",
    props: {
      markdownText: { type: String, default: "" },
    },
    emits: ["insert-snippet", "load-sample", "jump-line", "open-screenshot", "tidy-markdown"],
    template: `
      <aside class="card ef-card border shadow-sm" aria-label="Format V1.2 Assistant">
        <div class="card-header py-2 d-flex flex-wrap justify-content-between align-items-center gap-2 bg-body-tertiary">
          <strong class="small"><i class="bi bi-stars me-1 text-primary" aria-hidden="true"></i>Format V1.2 Studio</strong>
          <ul class="nav nav-pills nav-fill small gap-1" role="tablist" aria-label="Format panel sections">
            <li v-for="t in tabs" :key="t.id" class="nav-item" role="presentation">
              <button type="button" class="nav-link py-1 px-2" :class="activeTab === t.id ? 'active bg-primary text-white' : 'text-body'"
                role="tab" :aria-selected="activeTab === t.id ? 'true' : 'false'"
                @click="switchTab(t.id)">{{ t.label }}
                <span v-if="t.id === 'check' && checkResult" class="badge ms-1"
                  :class="checkResult.issue_count ? 'text-bg-warning' : 'text-bg-success'">{{ checkResult.issue_count || 0 }}</span>
              </button>
            </li>
          </ul>
        </div>
        <div class="card-body p-3" tabindex="0" style="max-height: 540px; overflow-y: auto;">
          <!-- Format Guide Tab -->
          <div v-if="activeTab === 'guide'">
            <p class="small text-muted mb-2">
              ExamForge Format V1.2 supports standard plain papers and full STEM Markdown:
            </p>
            <div class="table-responsive">
              <table class="table table-sm table-bordered small mb-2">
                <thead>
                  <tr><th scope="col">Feature</th><th scope="col">Syntax</th></tr>
                </thead>
                <tbody>
                  <tr><th scope="row">Topics</th><td><code>## Subject</code>, <code>### Topic</code>, <code>#### Subtopic</code></td></tr>
                  <tr><th scope="row">Shared Groups</th><td><code>:::group 1-3 title="DI / Verbal / DM Title"</code> ... <code>:::</code> (binds Q1–Q3; or <code>Passage (Q. 1-3):</code>)</td></tr>
                  <tr><th scope="row">DI Charts</th><td>Fenced <code>chart</code> JSON (<code>pie</code>, <code>bar</code>, <code>line</code>, <code>scatter</code>; top-level or <code>data:{labels,datasets}</code>)</td></tr>
                  <tr><th scope="row">Metadata</th><td><code>{type=msq marks=4 negative=1 tags="cnn,dl" year=2025}</code></td></tr>
                  <tr><th scope="row">STEM TITA</th><td><code>{answer_kind=tuple|set|matrix}</code>, <code>0.693 [SigFigs: 3]</code></td></tr>
                  <tr><th scope="row">Written</th><td><code>{type=short_answer|long_answer word_min=40 word_max=200}</code></td></tr>
                  <tr><th scope="row">Rubric</th><td><code>Model answer:</code> followed by <code>Rubric:</code> bullets with <code>(2 marks) [keywords: ...]</code></td></tr>
                  <tr><th scope="row">Math</th><td>Inline <code>$x^2$</code> (Pandoc space rule keeps ₹5 and $10 safe), display <code>$$...$$</code></td></tr>
                  <tr><th scope="row">Widgets</th><td>Fenced <code>python</code>, <code>chart</code>, <code>confusion</code>, <code>graph</code>, <code>mermaid</code>, <code>svg</code></td></tr>
                  <tr><th scope="row">Safe Rules</th><td>Number <code>Q1.</code>..<code>QN.</code>; keep quarters <code>Q1:..Q4:</code> inline/in tables; omit <code>---</code> directly after options</td></tr>
                  <tr><th scope="row">Assertion &amp; Match</th><td><code>{type=assertion_reason}</code>, <code>{type=match_following}</code>, inner items <code>(1)</code>/<code>(2)</code> or <code>I.</code>/<code>II.</code></td></tr>
                  <tr><th scope="row">Figures</th><td><code>![alt text](fig:KEY "Caption")</code> (zip bundle, paste Ctrl+V, or <strong>+ Screenshot</strong>)</td></tr>
                  <tr><th scope="row">Underlines &amp; Blanks</th><td><code>&lt;u&gt;word&lt;/u&gt;</code>, <code>__word__</code> or <code>++word++</code>; blanks <code>_____</code> (key <code>a ;; b</code>); PYQ <code>year=2024 source="SNAP 2024"</code></td></tr>
                </tbody>
              </table>
            </div>
            <button type="button" class="btn btn-outline-primary btn-sm" @click="downloadGuide" v-if="guideMd">
              <i class="bi bi-file-earmark-text me-1" aria-hidden="true"></i>Copy Full Spec (FORMAT_V1_2.md)
            </button>
            <span v-if="copiedMsg" class="small text-success ms-2">{{ copiedMsg }}</span>
          </div>

          <!-- Insert Snippets Tab -->
          <div v-if="activeTab === 'insert'">
            <p class="small text-muted mb-2">Click any building block to insert at cursor:</p>
            <div class="d-flex flex-wrap gap-2">
              <button type="button" id="fpInsertScreenshotBtn"
                class="btn btn-outline-primary btn-sm" @click="$emit('open-screenshot')">
                <i class="bi bi-image me-1" aria-hidden="true"></i>+ Screenshot / Crop
              </button>
              <button v-for="sn in snippets" :key="sn.id" type="button"
                class="btn btn-outline-secondary btn-sm" @click="$emit('insert-snippet', sn.code)">
                + {{ sn.label }}
              </button>
            </div>
          </div>

          <!-- AI Prompt Tab -->
          <div v-if="activeTab === 'prompt'">
            <div class="d-flex flex-wrap align-items-center gap-2 mb-2">
              <div class="btn-group btn-group-sm" role="group" aria-label="Select AI prompt format">
                <button type="button" id="fpPromptModeV12" class="btn"
                  :class="promptFormat === 'v12' ? 'btn-primary' : 'btn-outline-secondary'"
                  @click="promptFormat = 'v12'">Markdown (V1.2)</button>
                <button type="button" id="fpPromptModeV11" class="btn"
                  :class="promptFormat === 'v11' ? 'btn-primary' : 'btn-outline-secondary'"
                  @click="promptFormat = 'v11'">PDF / Plain (V1.1)</button>
              </div>
              <button v-if="promptFormat === 'v12'" type="button" class="btn btn-primary btn-sm" @click="copyPrompt">
                <i class="bi bi-clipboard me-1" aria-hidden="true"></i>Copy V1.2 AI Prompt
              </button>
              <button v-else type="button" class="btn btn-primary btn-sm" @click="copyPrompt">
                <i class="bi bi-clipboard me-1" aria-hidden="true"></i>Copy V1.1 PDF Prompt
              </button>
              <a v-if="promptFormat === 'v12'" class="btn btn-outline-secondary btn-sm" href="/api/import/generator-prompt-v1-2" target="_blank" rel="noopener">
                <i class="bi bi-download me-1" aria-hidden="true"></i>Download V1.2 .txt
              </a>
              <a v-else class="btn btn-outline-secondary btn-sm" href="/api/import/generator-prompt" target="_blank" rel="noopener">
                <i class="bi bi-download me-1" aria-hidden="true"></i>Download V1.1 .txt
              </a>
              <button type="button" class="btn btn-outline-secondary btn-sm" @click="$emit('tidy-markdown')" :disabled="!markdownText.trim()">
                <i class="bi bi-magic me-1" aria-hidden="true"></i>Tidy Paste
              </button>
              <span v-if="copiedMsg" class="small text-success align-self-center">{{ copiedMsg }}</span>
            </div>
            <p class="small text-muted mb-2">
              {{ promptFormat === 'v11'
                ? 'Paste this prompt into an LLM to format clean PDFs or structured plain text with Verbal passages, DM caselets, DI sets, grammar blanks, and PYQ tags.'
                : 'Paste this prompt into an LLM so Verbal passages, DM caselets, DI tables/charts, grammar PYQs, STEM code/math, and answer keys match ExamForge directly.' }}
            </p>
            <pre class="p-2 rounded border bg-body-tertiary small ef-mono mb-0" tabindex="0" style="max-height: 300px; overflow: auto; white-space: pre-wrap;">{{ activePromptText || 'Loading prompt...' }}</pre>
          </div>

          <!-- Samples Tab -->
          <div v-if="activeTab === 'samples'">
            <div class="d-flex flex-wrap gap-2 mb-3">
              <a class="btn btn-outline-secondary btn-sm" href="/api/import/sample-stem.md">30Q .md</a>
              <a class="btn btn-outline-secondary btn-sm" href="/api/import/sample-stem.json">30Q .json</a>
              <a class="btn btn-outline-secondary btn-sm" href="/api/import/sample-stem.pdf">30Q .pdf</a>
            </div>
            <div v-for="sm in samples" :key="sm.id" class="border rounded p-2 mb-2 bg-body-tertiary">
              <div class="d-flex justify-content-between align-items-center gap-2 flex-wrap">
                <div>
                  <strong class="small d-block">{{ sm.title }}</strong>
                  <span class="badge bg-secondary-subtle text-body">{{ sm.count }} questions</span>
                </div>
                <div class="d-flex gap-1">
                  <button type="button" class="btn btn-outline-secondary btn-sm" @click="previewSampleId = (previewSampleId === sm.id ? '' : sm.id)">
                    {{ previewSampleId === sm.id ? 'Hide' : 'Preview' }}
                  </button>
                  <button type="button" class="btn btn-primary btn-sm" @click="$emit('load-sample', sm.markdown)">Load</button>
                </div>
              </div>
              <div v-if="previewSampleId === sm.id" class="mt-2 pt-2 border-top">
                <ef-rich :content="sm.markdown" content-format="md" :question-id="'sample-' + sm.id" scope="sample" />
              </div>
            </div>
            <p v-if="samplesLoading" class="small text-muted">Loading samples...</p>
          </div>

          <!-- Live Check Tab -->
          <div v-if="activeTab === 'check'">
            <div class="d-flex justify-content-between align-items-center mb-2">
              <span class="small fw-semibold">Live Format Diagnostics</span>
              <button type="button" class="btn btn-outline-secondary btn-sm py-0 px-2" @click="runCheck" :disabled="checking">
                {{ checking ? 'Checking...' : 'Re-check' }}
              </button>
            </div>
            <div v-if="checkResult" class="small">
              <div class="d-flex flex-wrap gap-2 mb-2">
                <span class="badge text-bg-primary">{{ checkResult.question_count }} questions</span>
                <span class="badge" :class="checkResult.issue_count ? 'text-bg-warning' : 'text-bg-success'">
                  {{ checkResult.issue_count }} issues
                </span>
                <span v-for="(cnt, tp) in (checkResult.counts_by_type || {})" :key="tp" class="badge bg-secondary-subtle text-body">
                  {{ tp }}: {{ cnt }}
                </span>
              </div>
              <div v-if="checkResult.issues && checkResult.issues.length" class="list-group list-group-flush border rounded">
                <button v-for="(iss, i) in checkResult.issues" :key="i" type="button"
                  class="list-group-item list-group-item-action py-1 px-2 text-start small"
                  @click="$emit('jump-line', iss.line)">
                  <span class="badge me-1" :class="iss.severity === 'error' ? 'text-bg-danger' : 'text-bg-warning'">Line {{ iss.line }}</span>
                  {{ iss.message }}
                </button>
              </div>
              <p v-else class="text-success mb-0"><i class="bi bi-check-circle me-1" aria-hidden="true"></i>No syntax warnings detected.</p>
            </div>
            <p v-else class="small text-muted mb-0">Start typing or paste Markdown to inspect syntax and line warnings.</p>
          </div>

          <!-- Rich Preview Tab -->
          <div v-if="activeTab === 'preview'">
            <ef-rich v-if="markdownText.trim()" :content="markdownText" content-format="md" question-id="panel-live-preview" scope="preview" :show-missing-alt-warning="true" />
            <p v-else class="small text-muted mb-0">Enter Markdown on the left to preview rendered formulas, code, charts, matrices, and diagrams.</p>
          </div>
        </div>
      </aside>
    `,
    setup(props) {
      const { ref, computed, watch, onMounted } = Vue;
      const activeTab = ref("guide");
      const tabs = [
        { id: "guide", label: "Guide" },
        { id: "insert", label: "Insert" },
        { id: "prompt", label: "AI prompt" },
        { id: "samples", label: "Samples" },
        { id: "check", label: "Live check" },
        { id: "preview", label: "Preview" },
      ];
      const snippets = SNIPPETS;
      const promptFormat = ref("v12");
      const promptText = ref("");
      const promptTextV11 = ref("");
      const activePromptText = computed(() =>
        promptFormat.value === "v11" ? (promptTextV11.value || promptText.value) : promptText.value
      );
      const guideMd = ref("");
      const samples = ref([]);
      const samplesLoaded = ref(false);
      const samplesLoading = ref(false);
      const previewSampleId = ref("");
      const copiedMsg = ref("");
      const checking = ref(false);
      const checkResult = ref(null);
      let debounceTimer = null;

      async function loadResources() {
        if (samplesLoaded.value || samplesLoading.value) return;
        samplesLoading.value = true;
        try {
          const data = await api.get("/api/import/samples");
          promptText.value = data.prompt_v12 || "";
          promptTextV11.value = data.prompt_v11 || "";
          guideMd.value = data.guide_md || "";
          samples.value = data.samples || [];
          samplesLoaded.value = true;
        } catch (_) {
        } finally {
          samplesLoading.value = false;
        }
      }

      async function runCheck() {
        const text = String(props.markdownText || "");
        if (!text.trim()) {
          checkResult.value = { question_count: 0, issue_count: 0, counts_by_type: {}, issues: [] };
          return;
        }
        checking.value = true;
        try {
          checkResult.value = await api.post("/api/import/markdown/check", { markdown: text });
        } catch (_) {
        } finally {
          checking.value = false;
        }
      }

      function switchTab(id) {
        activeTab.value = id;
        if (id === "samples" || id === "prompt" || id === "guide") {
          loadResources();
        }
        if (id === "check") {
          runCheck();
        }
      }

      async function copyPrompt() {
        if (!promptText.value && !promptTextV11.value) await loadResources();
        try {
          await navigator.clipboard?.writeText(activePromptText.value || "");
          copiedMsg.value = promptFormat.value === "v11" ? "V1.1 PDF prompt copied!" : "V1.2 prompt copied!";
          setTimeout(() => { copiedMsg.value = ""; }, 2000);
        } catch (_) { }
      }

      async function downloadGuide() {
        try {
          await navigator.clipboard?.writeText(guideMd.value || "");
          copiedMsg.value = "Spec copied!";
          setTimeout(() => { copiedMsg.value = ""; }, 2000);
        } catch (_) { }
      }

      watch(() => props.markdownText, () => {
        if (debounceTimer) clearTimeout(debounceTimer);
        debounceTimer = setTimeout(() => {
          if (activeTab.value === "check" || (props.markdownText || "").trim().length > 10) {
            runCheck();
          }
        }, 400);
      });

      onMounted(() => {
        loadResources();
      });

      return {
        activeTab,
        tabs,
        snippets,
        promptFormat,
        promptText,
        promptTextV11,
        activePromptText,
        guideMd,
        samples,
        samplesLoading,
        previewSampleId,
        copiedMsg,
        checking,
        checkResult,
        switchTab,
        copyPrompt,
        downloadGuide,
        runCheck,
      };
    },
  };
})();
if (typeof window !== "undefined") window.FormatPanel = FormatPanel;
