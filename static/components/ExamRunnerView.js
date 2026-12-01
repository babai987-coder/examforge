/* Section 2b: Exam Runner (Server-Authoritative Timer + Dual Offline Autosave) */

const ExamRunnerView = {
  template: `
    <div v-if="loading" class="p-5 text-center">
      <div class="spinner-border text-primary" role="status"></div>
      <div class="mt-2 text-muted">Loading exam...</div>
    </div>

    <div v-else-if="attempt && exam">
      <!-- Sticky Exam Topbar -->
      <div class="ef-exam-topbar d-flex flex-wrap justify-content-between align-items-center gap-2">
        <div class="d-flex align-items-center gap-3">
          <button class="btn btn-sm ef-icon-btn" @click="$router.push('/take-test')" title="Exit (progress is autosaved)">
            <i class="bi bi-arrow-left"></i>
          </button>
          <div>
            <div class="fw-bold">{{ exam.title }}</div>
            <div class="small text-secondary">
              Q {{ currentIdx + 1 }} of {{ questions.length }}
              <span v-if="tabSwitches > 0" class="ms-2 text-warning">
                <i class="bi bi-exclamation-triangle me-1"></i>Tab switches: {{ tabSwitches }}
              </span>
            </div>
          </div>
        </div>

        <div class="d-flex align-items-center gap-3">
          <span class="badge" :class="syncStatus === 'Saved' ? 'bg-success-subtle text-success' : 'bg-warning text-dark'">
            <i class="bi" :class="syncStatus === 'Saved' ? 'bi-cloud-check' : 'bi-wifi-off'"></i>
            {{ syncStatus }}
          </span>
          <div class="ef-timer-pill" :class="timerStateClass" aria-live="polite">
            <i class="bi bi-clock me-2"></i>{{ formattedTimer }}
          </div>
          <button class="btn btn-sm ef-icon-btn d-none d-md-inline-flex" @click="toggleFullscreen" title="Toggle Fullscreen">
            <i class="bi" :class="isFullscreen ? 'bi-fullscreen-exit' : 'bi-fullscreen'"></i>
          </button>
        </div>
      </div>

      <!-- Main Exam Body -->
      <div class="container-fluid py-4 px-3 px-lg-4">
        <div class="row g-4">
          <div class="col-lg-8">
            <div class="ef-card" v-if="currentQ" ref="questionCardRef">
              <div class="d-flex justify-content-between align-items-center mb-3 pb-2 border-bottom">
                <div class="d-flex align-items-center gap-2">
                  <span class="badge ef-badge-accent fs-6">Question {{ currentQ.number }}</span>
                  <span class="badge bg-secondary-subtle text-body">{{ currentQ.subject }} · {{ currentQ.topic }}</span>
                </div>
                <div class="small text-muted">
                  +{{ exam.marks_correct }} / -{{ exam.marks_negative }}
                </div>
              </div>

              <div class="fs-5 mb-4 lh-base" style="white-space: pre-line;" dir="auto">{{ currentQ.text }}</div>

              <div v-if="currentQ.image_path" class="mb-4 text-center">
                <img :src="'/uploads/' + currentQ.image_path" class="img-fluid rounded border" style="max-height: 320px;" alt="Question diagram" />
              </div>

              <!-- Numerical / Fill Blank Input -->
              <div v-if="currentQ.question_type === 'numerical' || currentQ.question_type === 'fill_blank'" class="mb-4">
                <label class="form-label fw-semibold">Enter your answer:</label>
                <input
                  type="text"
                  class="form-control form-control-lg ef-mono"
                  style="max-width: 260px;"
                  :value="currentResp.chosen_option || ''"
                  @input="setNumerical($event.target.value)"
                  placeholder="Type answer..."
                />
              </div>

              <!-- Clickable Option Cards (Single / Multiple / Snapshot) -->
              <div v-else class="d-flex flex-column gap-3 mb-4">
                <button
                  v-for="opt in ['A', 'B', 'C', 'D']"
                  :key="opt"
                  type="button"
                  class="ef-option-card"
                  :class="{ selected: isOptionSelected(opt) }"
                  :aria-pressed="isOptionSelected(opt)"
                  @click="selectOption(opt)"
                >
                  <span class="ef-option-badge">{{ opt }}</span>
                  <span class="pt-1" dir="auto">{{ currentQ.options[opt] || 'Option ' + opt }}</span>
                </button>
              </div>

              <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 pt-3 border-top">
                <div class="d-flex gap-2">
                  <button class="btn btn-outline-secondary btn-sm" @click="prevQuestion" :disabled="currentIdx === 0">
                    <i class="bi bi-chevron-left me-1"></i>Previous (P)
                  </button>
                  <button
                    class="btn btn-sm"
                    :class="currentResp.marked ? 'btn-warning' : 'btn-outline-warning'"
                    @click="toggleMark"
                  >
                    <i class="bi bi-bookmark-fill me-1"></i>{{ currentResp.marked ? 'Marked' : 'Mark for Review (M)' }}
                  </button>
                  <button class="btn btn-outline-danger btn-sm" @click="clearOption" :disabled="!currentResp.chosen_option">
                    Clear (C)
                  </button>
                </div>
                <button class="btn btn-ef-primary btn-sm" @click="nextQuestion" :disabled="currentIdx === questions.length - 1">
                  Save &amp; Next (N)<i class="bi bi-chevron-right ms-1"></i>
                </button>
              </div>
            </div>
          </div>

          <div class="col-lg-4">
            <div class="ef-card sticky-top" style="top: 84px;">
              <h6 class="mb-3">Question Palette</h6>
              <div class="ef-palette-grid mb-3">
                <button
                  v-for="(q, idx) in questions"
                  :key="q.id"
                  type="button"
                  class="ef-q-btn"
                  :class="[responses[q.id]?.status || 'not_visited', { current: idx === currentIdx }]"
                  :aria-label="'Question ' + (idx + 1) + ', ' + paletteStateText(q.id)"
                  @click="goTo(idx)"
                >
                  <span>{{ idx + 1 }}</span>
                  <i v-if="paletteIcon(q.id)" :class="paletteIcon(q.id)" style="font-size: 0.6rem; margin-left: 1px;" aria-hidden="true"></i>
                </button>
              </div>
              <div class="row g-2 small text-muted">
                <div class="col-6"><span class="badge bg-success me-1">&nbsp;</span>Answered ({{ counts.answered }})</div>
                <div class="col-6"><span class="badge bg-danger me-1">&nbsp;</span>Not Answered ({{ counts.not_answered }})</div>
                <div class="col-6"><span class="badge bg-warning me-1">&nbsp;</span>Marked ({{ counts.marked }})</div>
                <div class="col-6"><span class="badge bg-secondary me-1">&nbsp;</span>Not Visited ({{ counts.not_visited }})</div>
              </div>
              <div class="mt-3 pt-2 border-top small text-muted d-flex justify-content-between">
                <span>Auto-submits when timer ends</span>
                <span>{{ lastSavedLabel }}</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  `,

  setup() {
    const { ref, reactive, computed, onMounted, onUnmounted, nextTick } = Vue;
    const route = VueRouter.useRoute();
    const router = VueRouter.useRouter();

    const loading = ref(true);
    const attempt = ref(null);
    const exam = ref(null);
    const questions = ref([]);
    const responses = reactive({});
    const currentIdx = ref(0);
    const remainingSec = ref(3600);
    const totalDurationSec = ref(3600);
    const elapsedSec = ref(0);
    const tabSwitches = ref(0);
    const submitModalOpen = ref(false);
    const submitting = ref(false);
    const isFullscreen = ref(false);
    const syncStatus = ref("Saved");
    const lastSavedLabel = ref("Synced");
    const questionCardRef = ref(null);

    let serverDeadlineMs = 0;
    let tickTimer = null;
    let autosaveTimer = null;
    let resyncTimer = null;

    const currentQ = computed(() => questions.value[currentIdx.value] || null);
    const currentResp = computed(() => (currentQ.value ? responses[currentQ.value.id] : {}));
    const localMirrorKey = () => `ef_attempt_${route.params.attemptId}`;

    const formattedTimer = computed(() => {
      const s = Math.max(0, remainingSec.value);
      const hrs = Math.floor(s / 3600);
      const mins = Math.floor((s % 3600) / 60);
      const secs = s % 60;
      const pad = (n) => String(n).padStart(2, "0");
      return hrs > 0 ? `${pad(hrs)}:${pad(mins)}:${pad(secs)}` : `${pad(mins)}:${pad(secs)}`;
    });

    const timerStateClass = computed(() => {
      const ratio = totalDurationSec.value > 0 ? remainingSec.value / totalDurationSec.value : 1;
      if (ratio <= 0.1) return "red";
      if (ratio <= 0.25) return "amber";
      return "";
    });

    const counts = computed(() => {
      const c = { answered: 0, not_answered: 0, marked: 0, answered_marked: 0, not_visited: 0 };
      for (const q of questions.value) {
        const st = responses[q.id]?.status || "not_visited";
        c[st] = (c[st] || 0) + 1;
      }
      return c;
    });

    function mirrorLocal() {
      try {
        localStorage.setItem(localMirrorKey(), JSON.stringify({
          savedAt: Date.now(),
          responses: Object.values(responses),
        }));
      } catch (_) {}
    }

    function updateStatus(qid) {
      const r = responses[qid];
      if (!r) return;
      r.rev = (r.rev || 0) + 1;
      if (r.chosen_option && r.marked) r.status = "answered_marked";
      else if (r.chosen_option) r.status = "answered";
      else if (r.marked) r.status = "marked";
      else r.status = "not_answered";
      mirrorLocal();
    }

    function markVisited(idx) {
      const q = questions.value[idx];
      if (!q) return;
      const r = responses[q.id];
      if (r && r.status === "not_visited") {
        r.status = "not_answered";
      }
    }

    function goTo(idx) {
      if (idx < 0 || idx >= questions.value.length) return;
      currentIdx.value = idx;
      markVisited(idx);
      nextTick(() => renderMathIn(questionCardRef.value));
    }

    function isOptionSelected(opt) {
      const val = currentResp.value?.chosen_option || "";
      if (currentQ.value?.question_type === "multiple_correct") {
        return val.split(",").includes(opt);
      }
      return val === opt;
    }

    function selectOption(opt) {
      const q = currentQ.value;
      if (!q) return;
      if (q.question_type === "multiple_correct") {
        const cur = new Set((responses[q.id].chosen_option || "").split(",").filter(Boolean));
        if (cur.has(opt)) cur.delete(opt);
        else cur.add(opt);
        responses[q.id].chosen_option = Array.from(cur).sort().join(",") || null;
      } else {
        responses[q.id].chosen_option = opt;
      }
      updateStatus(q.id);
    }

    function setNumerical(val) {
      const q = currentQ.value;
      if (!q) return;
      responses[q.id].chosen_option = val.trim() || null;
      updateStatus(q.id);
    }

    function clearOption() {
      const q = currentQ.value;
      if (!q) return;
      responses[q.id].chosen_option = null;
      updateStatus(q.id);
    }

    function toggleMark() {
      const q = currentQ.value;
      if (!q) return;
      responses[q.id].marked = !responses[q.id].marked;
      updateStatus(q.id);
    }

    function nextQuestion() {
      if (currentIdx.value < questions.value.length - 1) goTo(currentIdx.value + 1);
    }

    function prevQuestion() {
      if (currentIdx.value > 0) goTo(currentIdx.value - 1);
    }

    function syncServerClock(att) {
      if (att.ends_at && att.server_now) {
        const serverNowMs = new Date(att.server_now + "Z").getTime();
        const endsMs = new Date(att.ends_at + "Z").getTime();
        const offset = serverNowMs - Date.now();
        serverDeadlineMs = endsMs - offset;
        remainingSec.value = Math.max(0, Math.floor((serverDeadlineMs - Date.now()) / 1000));
      } else {
        remainingSec.value = att.remaining_sec ?? totalDurationSec.value;
        serverDeadlineMs = Date.now() + remainingSec.value * 1000;
      }
    }

    async function saveProgress() {
      if (!attempt.value || attempt.value.status === "submitted") return;
      mirrorLocal();
      if (!navigator.onLine) {
        syncStatus.value = "Offline, will sync";
        return;
      }
      try {
        const res = await api.post(`/api/attempts/${attempt.value.id}/autosave`, {
          time_spent_sec: elapsedSec.value,
          tab_switches: tabSwitches.value,
          responses: Object.values(responses),
        });
        if (res.expired) {
          localStorage.removeItem(localMirrorKey());
          clearInterval(tickTimer);
          clearInterval(autosaveTimer);
          store.toast("Time's up! Your test was finalized automatically.", "info");
          router.replace(`/solutions?attempt=${attempt.value.id}`);
          return;
        }
        syncStatus.value = "Saved";
        if (typeof res.remaining_sec === "number") {
          remainingSec.value = res.remaining_sec;
          serverDeadlineMs = Date.now() + res.remaining_sec * 1000;
        }
        lastSavedLabel.value = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
      } catch (_) {
        syncStatus.value = "Offline, will sync";
      }
    }

    async function submitTest() {
      if (submitting.value) return;
      submitting.value = true;
      try {
        const res = await api.post(`/api/attempts/${attempt.value.id}/submit`, {
          time_spent_sec: elapsedSec.value,
          tab_switches: tabSwitches.value,
          responses: Object.values(responses),
        });
        localStorage.removeItem(localMirrorKey());
        if (res.is_personal_best && typeof window.confetti === "function") {
          window.confetti({ particleCount: 90, spread: 70, origin: { y: 0.6 } });
          store.toast("New Personal Best! Great job!", "success");
        } else {
          store.toast("Test submitted! View your solutions and error analysis.", "success");
        }
        router.push(`/solutions?attempt=${attempt.value.id}`);
      } catch (err) {
        store.toast(err.message, "error");
        submitting.value = false;
      }
    }

    function toggleFullscreen() {
      if (!document.fullscreenElement) {
        document.documentElement.requestFullscreen?.().catch(() => {});
        isFullscreen.value = true;
      } else {
        document.exitFullscreen?.().catch(() => {});
        isFullscreen.value = false;
      }
    }

    function onVisibilityChange() {
      if (document.hidden && attempt.value?.status === "in_progress") {
        tabSwitches.value += 1;
        store.toast("Tab switch detected and recorded.", "error");
      } else if (!document.hidden) {
        saveProgress();
      }
    }

    function onKeyDown(e) {
      if (["INPUT", "TEXTAREA"].includes(document.activeElement?.tagName)) return;
      const k = e.key.toUpperCase();
      if (["A", "B", "C", "D"].includes(k)) selectOption(k);
      else if (k === "N") nextQuestion();
      else if (k === "P") prevQuestion();
      else if (k === "M") toggleMark();
      else if (k === "C") clearOption();
    }

    onMounted(async () => {
      try {
        const res = await api.get(`/api/attempts/${route.params.attemptId}`);
        attempt.value = res.attempt;
        exam.value = res.exam;
        if (attempt.value.status === "submitted") {
          store.toast("Test time ended — moved to Completed Tests.", "info");
          router.replace(`/solutions?attempt=${attempt.value.id}`);
          return;
        }
        questions.value = res.questions || [];
        totalDurationSec.value = (exam.value.duration_min || 60) * 60;
        elapsedSec.value = attempt.value.time_spent_sec || 0;
        tabSwitches.value = attempt.value.tab_switches || 0;
        syncServerClock(attempt.value);

        for (const q of questions.value) {
          responses[q.id] = q.response || {
            question_id: q.id,
            chosen_option: null,
            status: "not_visited",
            marked: false,
            time_spent_sec: 0,
            rev: 0,
          };
        }

        // Reconcile offline mirror using integer rev (higher rev wins)
        try {
          const rawLocal = localStorage.getItem(localMirrorKey());
          if (rawLocal) {
            const parsed = JSON.parse(rawLocal);
            for (const lr of parsed.responses || []) {
              const cur = responses[lr.question_id];
              if (cur && (lr.rev || 0) > (cur.rev || 0)) {
                Object.assign(cur, lr);
              }
            }
          }
        } catch (_) {}

        markVisited(0);
        loading.value = false;
        await nextTick();
        renderMathIn(questionCardRef.value);

        // Server-authoritative countdown tick
        tickTimer = setInterval(() => {
          const secsLeft = Math.max(0, Math.floor((serverDeadlineMs - Date.now()) / 1000));
          remainingSec.value = secsLeft;
          elapsedSec.value += 1;
          const cq = currentQ.value;
          if (cq && responses[cq.id]) {
            responses[cq.id].time_spent_sec = (responses[cq.id].time_spent_sec || 0) + 1;
          }
          if (secsLeft <= 0) {
            clearInterval(tickTimer);
            submitTest();
          }
        }, 1000);

        autosaveTimer = setInterval(saveProgress, 5000);
        resyncTimer = setInterval(saveProgress, 30000);
        window.addEventListener("online", saveProgress);
        document.addEventListener("visibilitychange", onVisibilityChange);
        window.addEventListener("keydown", onKeyDown);
      } catch (err) {
        store.toast(err.message, "error");
        loading.value = false;
      }
    });

    onUnmounted(() => {
      clearInterval(tickTimer);
      clearInterval(autosaveTimer);
      clearInterval(resyncTimer);
      window.removeEventListener("online", saveProgress);
      document.removeEventListener("visibilitychange", onVisibilityChange);
      window.removeEventListener("keydown", onKeyDown);
      saveProgress();
    });

    function paletteStateText(qId) {
      const st = responses[qId]?.status || "not_visited";
      if (st === "answered_marked") return "answered, marked";
      if (st === "answered") return "answered";
      if (st === "marked") return "marked";
      if (st === "not_answered") return "not answered";
      return "not visited";
    }

    function paletteIcon(qId) {
      const st = responses[qId]?.status || "not_visited";
      if (st === "answered_marked") return "bi-bookmark-check-fill";
      if (st === "answered") return "bi-check-lg";
      if (st === "marked") return "bi-bookmark-fill";
      if (st === "not_answered") return "bi-dash";
      return "";
    }

    return {
      paletteStateText,
      paletteIcon,
      loading,
      attempt,
      exam,
      questions,
      responses,
      currentIdx,
      currentQ,
      currentResp,
      remainingSec,
      formattedTimer,
      timerStateClass,
      tabSwitches,
      counts,
      submitModalOpen,
      submitting,
      isFullscreen,
      syncStatus,
      lastSavedLabel,
      questionCardRef,
      goTo,
      isOptionSelected,
      selectOption,
      setNumerical,
      clearOption,
      toggleMark,
      nextQuestion,
      prevQuestion,
      submitTest,
      toggleFullscreen,
    };
  },
};
