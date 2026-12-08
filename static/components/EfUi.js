/* ExamForge Shared UI Component Library (Prompt 21 Part 1 — Calm Study Companion) */

const _EF_EMPTY_SVGS = {
  tasks: {
    viewBox: "0 0 80 64",
    paths: [
      { d: "M12 14h56v36H12z", stroke: "currentColor", sw: "2", fill: "none", rx: "8" },
      { d: "M22 26l4 4 8-8", stroke: "var(--ef-accent)", sw: "2.5", fill: "none" },
      { d: "M40 26h20M22 39h38", stroke: "currentColor", sw: "2", fill: "none", op: "0.45" },
    ],
  },
  notes: {
    viewBox: "0 0 80 64",
    paths: [
      { d: "M18 10h34l12 12v32H18z", stroke: "currentColor", sw: "2", fill: "none" },
      { d: "M52 10v12h12", stroke: "var(--ef-accent)", sw: "2", fill: "none" },
      { d: "M26 30h28M26 40h20", stroke: "currentColor", sw: "2", fill: "none", op: "0.5" },
    ],
  },
  errors: {
    viewBox: "0 0 80 64",
    paths: [
      { d: "M40 12c13 0 22 9 22 20s-9 20-22 20-22-9-22-20 9-20 22-20z", stroke: "currentColor", sw: "2", fill: "none" },
      { d: "M31 32l6 6 12-12", stroke: "var(--ef-success, #16a34a)", sw: "2.5", fill: "none" },
    ],
  },
  exams: {
    viewBox: "0 0 80 64",
    paths: [
      { d: "M16 14h48v38H16z", stroke: "currentColor", sw: "2", fill: "none" },
      { d: "M24 26h32M24 35h22M24 44h14", stroke: "var(--ef-accent)", sw: "2", fill: "none" },
    ],
  },
  goals: {
    viewBox: "0 0 80 64",
    paths: [
      { d: "M40 10a22 22 0 1 0 0 44 22 22 0 0 0 0-44z", stroke: "currentColor", sw: "2", fill: "none", op: "0.45" },
      { d: "M40 20a12 12 0 1 0 0 24 12 12 0 0 0 0-24z", stroke: "var(--ef-accent)", sw: "2", fill: "none" },
      { d: "M40 32m-3 0a3 3 0 1 0 6 0 3 3 0 1 0-6 0", stroke: "var(--ef-accent)", sw: "2", fill: "var(--ef-accent)" },
    ],
  },
};

const EfPageHeader = {
  props: {
    title: { type: String, required: true },
    description: { type: String, default: "" },
    primaryLabel: { type: String, default: "" },
    primaryIcon: { type: String, default: "" },
    helpTip: { type: String, default: "" },
    overflowItems: { type: Array, default: () => [] },
  },
  emits: ["primary"],
  template: `
    <div class="ef-page-header d-flex flex-wrap justify-content-between align-items-start gap-3 mb-4">
      <div class="flex-grow-1" style="min-width: 240px;">
        <div class="d-flex align-items-center gap-2">
          <h1 class="ef-h1 mb-0">{{ title }}</h1>
          <div v-if="helpTip" class="position-relative d-inline-block">
            <button
              type="button"
              class="btn btn-sm ef-ghost-btn ef-touch-target px-2"
              :aria-expanded="helpOpen ? 'true' : 'false'"
              aria-label="How this works"
              title="How this works"
              @click="helpOpen = !helpOpen"
            >
              <i class="bi bi-question-circle" aria-hidden="true"></i>
            </button>
            <div v-if="helpOpen" class="ef-popover-card shadow-sm p-3" role="status">
              <div class="d-flex justify-content-between align-items-start gap-2">
                <p class="small mb-0">{{ helpTip }}</p>
                <button type="button" class="btn-close" aria-label="Close help tip" @click="helpOpen = false"></button>
              </div>
            </div>
          </div>
        </div>
        <p v-if="description" class="ef-subtitle mb-0 mt-1">{{ description }}</p>
      </div>
      <div class="d-flex flex-wrap align-items-center gap-2">
        <slot name="actions"></slot>
        <button
          v-if="primaryLabel"
          type="button"
          class="btn btn-ef-primary ef-touch-target"
          @click="$emit('primary')"
        >
          <i v-if="primaryIcon" class="bi me-1" :class="primaryIcon" aria-hidden="true"></i>{{ primaryLabel }}
        </button>
        <div v-if="overflowItems && overflowItems.length" class="dropdown position-relative">
          <button
            type="button"
            class="btn btn-outline-secondary ef-touch-target"
            aria-label="More page actions"
            :aria-expanded="menuOpen ? 'true' : 'false'"
            @click="menuOpen = !menuOpen"
          >
            <i class="bi bi-three-dots" aria-hidden="true"></i>
          </button>
          <div v-if="menuOpen" class="ef-menu-popover shadow" role="menu">
            <button
              v-for="(item, i) in overflowItems"
              :key="i"
              type="button"
              role="menuitem"
              class="ef-menu-item w-100 text-start"
              :class="{ 'text-danger': item.danger }"
              @click="menuOpen = false; item.onClick && item.onClick()"
            >
              <i v-if="item.icon" class="bi me-2" :class="item.icon" aria-hidden="true"></i>{{ item.label }}
            </button>
          </div>
        </div>
      </div>
    </div>
  `,
  setup() {
    const { ref } = Vue;
    return { helpOpen: ref(false), menuOpen: ref(false) };
  },
};

const EfSectionCard = {
  props: {
    title: { type: String, default: "" },
    description: { type: String, default: "" },
    icon: { type: String, default: "" },
    padded: { type: Boolean, default: true },
  },
  template: `
    <section class="ef-card ef-section-card" :class="{ 'p-0': !padded }">
      <div v-if="title || description || $slots['header-actions']" class="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-3">
        <div>
          <h2 v-if="title" class="ef-h2 mb-0 d-flex align-items-center gap-2">
            <i v-if="icon" class="bi text-primary" :class="icon" aria-hidden="true"></i>
            <span>{{ title }}</span>
          </h2>
          <p v-if="description" class="ef-text-secondary mb-0 mt-1">{{ description }}</p>
        </div>
        <div v-if="$slots['header-actions']" class="d-flex flex-wrap align-items-center gap-2">
          <slot name="header-actions"></slot>
        </div>
      </div>
      <slot></slot>
    </section>
  `,
};

const EfStatChip = {
  props: {
    label: { type: String, required: true },
    value: { type: [String, Number], required: true },
    icon: { type: String, default: "" },
    tone: { type: String, default: "neutral" },
    active: { type: Boolean, default: false },
    clickable: { type: Boolean, default: false },
  },
  emits: ["click"],
  template: `
    <component
      :is="clickable ? 'button' : 'div'"
      :type="clickable ? 'button' : undefined"
      class="ef-stat-chip ef-tabular"
      :class="[toneClass, { 'is-active': active, 'is-clickable ef-touch-target': clickable }]"
      :aria-pressed="clickable ? (active ? 'true' : 'false') : undefined"
      @click="clickable && $emit('click')"
    >
      <i v-if="icon" class="bi" :class="icon" aria-hidden="true"></i>
      <span class="ef-stat-value">{{ value }}</span>
      <span class="ef-stat-label">{{ label }}</span>
    </component>
  `,
  setup(props) {
    const { computed } = Vue;
    const toneClass = computed(() => `ef-tone-${props.tone || "neutral"}`);
    return { toneClass };
  },
};

const EfSegmented = {
  props: {
    options: { type: Array, required: true },
    modelValue: { type: [String, Number], required: true },
    ariaLabel: { type: String, default: "Options" },
  },
  emits: ["update:modelValue"],
  template: `
    <div class="ef-segmented" role="group" :aria-label="ariaLabel">
      <button
        v-for="opt in options"
        :key="opt.id"
        type="button"
        class="ef-seg-btn ef-touch-target"
        :class="{ 'is-active': modelValue === opt.id }"
        :aria-pressed="modelValue === opt.id ? 'true' : 'false'"
        @click="$emit('update:modelValue', opt.id)"
      >
        <i v-if="opt.icon" class="bi me-1" :class="opt.icon" aria-hidden="true"></i>
        <span>{{ opt.label }}</span>
        <span v-if="opt.count !== undefined && opt.count !== null" class="ef-seg-count ef-tabular">{{ opt.count }}</span>
      </button>
    </div>
  `,
};

const EfFilterChip = {
  props: {
    label: { type: String, required: true },
    active: { type: Boolean, default: false },
    removable: { type: Boolean, default: false },
    count: { type: [Number, String], default: null },
  },
  emits: ["click", "remove"],
  template: `
    <span class="ef-filter-chip" :class="{ 'is-active': active }">
      <button
        type="button"
        class="ef-filter-chip-btn ef-touch-target"
        :aria-pressed="active ? 'true' : 'false'"
        @click="$emit('click')"
      >
        <span>{{ label }}</span>
        <span v-if="count !== null && count !== undefined" class="ef-seg-count ef-tabular">{{ count }}</span>
      </button>
      <button
        v-if="removable"
        type="button"
        class="ef-filter-chip-close"
        :aria-label="'Remove filter ' + label"
        @click.stop="$emit('remove')"
      >&times;</button>
    </span>
  `,
};

const EfChip = {
  props: {
    label: { type: String, required: true },
    color: { type: String, default: "" },
    icon: { type: String, default: "" },
    tone: { type: String, default: "neutral" },
  },
  template: `
    <span class="ef-chip" :class="'ef-tone-' + tone">
      <span v-if="color" class="ef-chip-dot" :style="{ backgroundColor: color }" aria-hidden="true"></span>
      <i v-else-if="icon" class="bi" :class="icon" aria-hidden="true"></i>
      <span>{{ label }}</span>
    </span>
  `,
};

const EfEmptyState = {
  props: {
    kind: { type: String, default: "tasks" },
    title: { type: String, required: true },
    description: { type: String, default: "" },
    primaryLabel: { type: String, default: "" },
    examples: { type: Array, default: () => [] },
  },
  emits: ["primary", "example"],
  template: `
    <div class="ef-empty-state text-center p-4">
      <svg
        v-if="svgSpec"
        width="80"
        height="64"
        :viewBox="svgSpec.viewBox"
        class="ef-empty-svg mb-2"
        aria-hidden="true"
      >
        <path
          v-for="(p, idx) in svgSpec.paths"
          :key="idx"
          :d="p.d"
          :stroke="p.stroke"
          :stroke-width="p.sw"
          :fill="p.fill || 'none'"
          :opacity="p.op || 1"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
      </svg>
      <div class="ef-h3 mb-1">{{ title }}</div>
      <p v-if="description" class="ef-text-secondary mb-3 mx-auto" style="max-width: 440px;">{{ description }}</p>
      <div v-if="primaryLabel" class="mb-3">
        <button type="button" class="btn btn-ef-primary ef-touch-target" @click="$emit('primary')">
          {{ primaryLabel }}
        </button>
      </div>
      <div v-if="examples && examples.length" class="d-flex flex-wrap justify-content-center gap-2">
        <button
          v-for="(ex, i) in examples"
          :key="i"
          type="button"
          class="btn btn-sm btn-outline-secondary ef-example-chip ef-touch-target"
          @click="$emit('example', ex.value !== undefined ? ex.value : ex.label)"
        >
          <i class="bi bi-plus-circle me-1" aria-hidden="true"></i>{{ ex.label || ex }}
        </button>
      </div>
    </div>
  `,
  setup(props) {
    const { computed } = Vue;
    const svgSpec = computed(() => _EF_EMPTY_SVGS[props.kind] || _EF_EMPTY_SVGS.tasks);
    return { svgSpec };
  },
};

const EfDisclosure = {
  props: {
    label: { type: String, default: "More options" },
    open: { type: Boolean, default: false },
  },
  emits: ["update:open"],
  template: `
    <div class="ef-disclosure">
      <button
        type="button"
        class="ef-disclosure-trigger ef-touch-target"
        :aria-expanded="isOpen ? 'true' : 'false'"
        @click="toggle"
      >
        <i class="bi" :class="isOpen ? 'bi-chevron-down' : 'bi-chevron-right'" aria-hidden="true"></i>
        <span>{{ label }}</span>
      </button>
      <div v-if="isOpen" class="ef-disclosure-body pt-2">
        <slot></slot>
      </div>
    </div>
  `,
  setup(props, { emit }) {
    const { ref, watch } = Vue;
    const isOpen = ref(props.open);
    watch(() => props.open, (v) => { isOpen.value = v; });
    function toggle() {
      isOpen.value = !isOpen.value;
      emit("update:open", isOpen.value);
    }
    return { isOpen, toggle };
  },
};

const EfSheet = {
  props: {
    open: { type: Boolean, default: false },
    title: { type: String, default: "" },
    subtitle: { type: String, default: "" },
  },
  emits: ["close"],
  template: `
    <div
      v-if="open"
      class="ef-sheet-backdrop"
      role="dialog"
      aria-modal="true"
      :aria-label="title || 'Panel'"
      @click.self="$emit('close')"
    >
      <div class="ef-sheet-panel">
        <div class="d-flex justify-content-between align-items-start gap-2 pb-3 mb-3 border-bottom">
          <div>
            <h2 class="ef-h2 mb-0">{{ title }}</h2>
            <p v-if="subtitle" class="ef-text-secondary mb-0 mt-1">{{ subtitle }}</p>
          </div>
          <button type="button" class="btn btn-sm btn-outline-secondary ef-touch-target" aria-label="Close panel" @click="$emit('close')">
            <i class="bi bi-x-lg" aria-hidden="true"></i>
          </button>
        </div>
        <div class="ef-sheet-body">
          <slot></slot>
        </div>
      </div>
    </div>
  `,
  setup(props, { emit }) {
    const { onMounted, onUnmounted } = Vue;
    const onKey = (e) => {
      if (e.key === "Escape" && props.open) emit("close");
    };
    onMounted(() => window.addEventListener("keydown", onKey));
    onUnmounted(() => window.removeEventListener("keydown", onKey));
    return {};
  },
};

const EfProgressRing = {
  props: {
    percent: { type: Number, default: 0 },
    size: { type: Number, default: 56 },
    stroke: { type: Number, default: 6 },
    label: { type: String, default: "" },
    color: { type: String, default: "var(--ef-accent)" },
  },
  template: `
    <div
      class="ef-progress-ring d-inline-flex align-items-center justify-content-center position-relative"
      :style="{ width: size + 'px', height: size + 'px' }"
    >
      <svg :width="size" :height="size" :viewBox="'0 0 ' + size + ' ' + size" role="img" :aria-label="ariaLabel">
        <circle :cx="half" :cy="half" :r="radius" fill="none" stroke="var(--ef-border)" :stroke-width="stroke" />
        <circle
          :cx="half"
          :cy="half"
          :r="radius"
          fill="none"
          :stroke="color"
          :stroke-width="stroke"
          stroke-linecap="round"
          :stroke-dasharray="circ"
          :stroke-dashoffset="dashOffset"
          :transform="'rotate(-90 ' + half + ' ' + half + ')'"
        />
      </svg>
      <span class="position-absolute ef-tabular ef-ring-label">{{ label || (clampedPct + '%') }}</span>
    </div>
  `,
  setup(props) {
    const { computed } = Vue;
    const half = computed(() => props.size / 2);
    const radius = computed(() => Math.max(4, half.value - props.stroke));
    const circ = computed(() => Number((2 * Math.PI * radius.value).toFixed(2)));
    const clampedPct = computed(() => Math.min(100, Math.max(0, Math.round(Number(props.percent || 0)))));
    const dashOffset = computed(() => Number((circ.value * (1 - clampedPct.value / 100)).toFixed(2)));
    const ariaLabel = computed(() => `Progress ${clampedPct.value} percent`);
    return { half, radius, circ, clampedPct, dashOffset, ariaLabel };
  },
};

const EfTabs = {
  props: {
    items: { type: Array, required: true },
    modelValue: { type: String, required: true },
    ariaLabel: { type: String, default: "Section navigation" },
  },
  emits: ["update:modelValue"],
  template: `
    <nav class="ef-tabs-scroll" :aria-label="ariaLabel">
      <div class="d-inline-flex align-items-center gap-2" role="tablist">
        <button
          v-for="item in items"
          :key="item.id"
          type="button"
          role="tab"
          class="ef-tab-pill ef-touch-target"
          :class="{ 'is-active': modelValue === item.id }"
          :aria-selected="modelValue === item.id ? 'true' : 'false'"
          @click="$emit('update:modelValue', item.id)"
        >
          <i v-if="item.icon" class="bi" :class="item.icon" aria-hidden="true"></i>
          <span>{{ item.label }}</span>
        </button>
      </div>
    </nav>
  `,
};

const EfDatePick = {
  props: {
    modelValue: { type: String, default: "" },
    label: { type: String, default: "Date" },
    inputId: { type: String, default: "" },
  },
  emits: ["update:modelValue"],
  template: `
    <div class="ef-date-pick">
      <div class="d-flex flex-wrap align-items-center gap-1">
        <button
          v-for="preset in presets"
          :key="preset.iso"
          type="button"
          class="btn btn-sm ef-touch-target"
          :class="modelValue === preset.iso ? 'btn-ef-primary' : 'btn-outline-secondary'"
          @click="$emit('update:modelValue', preset.iso)"
        >{{ preset.label }}</button>
        <button
          type="button"
          class="btn btn-sm btn-outline-secondary ef-touch-target"
          :aria-expanded="showNative ? 'true' : 'false'"
          @click="showNative = !showNative"
        >
          <i class="bi bi-calendar3 me-1" aria-hidden="true"></i>{{ modelValue || 'Custom' }}
        </button>
      </div>
      <div v-if="showNative" class="mt-2">
        <label :for="uid" class="visually-hidden">{{ label }}</label>
        <input
          :id="uid"
          type="date"
          class="form-control form-control-sm ef-touch-target"
          :value="modelValue"
          @input="$emit('update:modelValue', $event.target.value)"
        />
      </div>
    </div>
  `,
  setup(props) {
    const { ref, computed } = Vue;
    const showNative = ref(false);
    const uid = computed(() => props.inputId || `ef-dp-${Math.random().toString(36).slice(2, 7)}`);
    const addDaysIso = (days) => {
      const d = new Date();
      d.setDate(d.getDate() + days);
      return d.toISOString().slice(0, 10);
    };
    const presets = [
      { label: "Today", iso: addDaysIso(0) },
      { label: "Tomorrow", iso: addDaysIso(1) },
      { label: "Next week", iso: addDaysIso(7) },
    ];
    return { showNative, uid, presets };
  },
};

const EfFilePick = {
  props: {
    accept: { type: String, default: "*/*" },
    label: { type: String, default: "Choose file" },
    hint: { type: String, default: "Drag & drop here, or browse from device" },
    multiple: { type: Boolean, default: false },
    compact: { type: Boolean, default: false },
    inputId: { type: String, default: "" },
  },
  emits: ["files"],
  template: `
    <div
      class="ef-file-pick"
      :class="{ 'is-compact': compact, 'is-dragging': dragging }"
      @dragover.prevent="dragging = true"
      @dragleave="dragging = false"
      @drop.prevent="onDrop"
    >
      <input
        :id="uid"
        ref="fileEl"
        type="file"
        class="visually-hidden"
        :accept="accept"
        :multiple="multiple"
        @change="onPick"
      />
      <label :for="uid" class="btn btn-outline-primary ef-touch-target mb-0" style="cursor: pointer;">
        <i class="bi bi-cloud-arrow-up me-1" aria-hidden="true"></i>{{ label }}
      </label>
      <div v-if="!compact && hint" class="ef-text-secondary mt-2">{{ hint }}</div>
    </div>
  `,
  setup(props, { emit }) {
    const { ref, computed } = Vue;
    const dragging = ref(false);
    const fileEl = ref(null);
    const uid = computed(() => props.inputId || `ef-fp-${Math.random().toString(36).slice(2, 7)}`);
    function onPick(e) {
      const list = Array.from(e.target?.files || []);
      if (list.length) emit("files", list);
      if (fileEl.value) fileEl.value.value = "";
    }
    function onDrop(e) {
      dragging.value = false;
      const list = Array.from(e.dataTransfer?.files || []);
      if (list.length) emit("files", list);
    }
    return { dragging, fileEl, uid, onPick, onDrop };
  },
};

const EfIconButton = {
  props: {
    icon: { type: String, required: true },
    label: { type: String, required: true },
    tone: { type: String, default: "secondary" },
    active: { type: Boolean, default: false },
  },
  emits: ["click"],
  template: `
    <button
      type="button"
      class="btn btn-sm ef-touch-target"
      :class="btnClass"
      :aria-label="label"
      :title="label"
      @click="$emit('click', $event)"
    >
      <i class="bi" :class="icon" aria-hidden="true"></i>
    </button>
  `,
  setup(props) {
    const { computed } = Vue;
    const btnClass = computed(() => {
      if (props.active) return "btn-ef-primary";
      if (props.tone === "danger") return "btn-outline-danger";
      return "btn-outline-secondary";
    });
    return { btnClass };
  },
};

const EfSkeleton = {
  props: {
    lines: { type: Number, default: 2 },
    height: { type: String, default: "72px" },
  },
  template: `
    <div class="ef-card" role="status" aria-busy="true" aria-label="Loading content">
      <div class="ef-skeleton" :style="{ height: height }"></div>
      <div v-for="n in lines" :key="n" class="ef-skeleton mt-2" style="height: 14px;" :style="{ width: (90 - n * 12) + '%' }"></div>
    </div>
  `,
};

if (typeof window !== "undefined") {
  window.EfUi = {
    EfPageHeader,
    EfSectionCard,
    EfStatChip,
    EfSegmented,
    EfFilterChip,
    EfChip,
    EfEmptyState,
    EfDisclosure,
    EfSheet,
    EfProgressRing,
    EfTabs,
    EfDatePick,
    EfFilePick,
    EfIconButton,
    EfSkeleton,
  };
}

