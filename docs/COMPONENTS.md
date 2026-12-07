# ExamForge Design System Components (`EfUi.js` + `EfModal.js`)

All components live in [EfUi.js](file:///Users/jatinchakrabarty/Downloads/WTC/static/components/EfUi.js) (plus [EfModal.js](file:///Users/jatinchakrabarty/Downloads/WTC/static/components/EfModal.js) and `store.toast`) and are registered globally on the Vue app inside [app.js](file:///Users/jatinchakrabarty/Downloads/WTC/static/js/app.js).

## 1. Layout & Headers
- **`<ef-page-header>`**: Standard page header with one `<h1>`, optional `"How this works"` help tip popover, primary button, custom `#actions` slot, and `overflow-items` menu (`[{ label, icon, onClick, danger }]`).
  ```html
  <ef-page-header
    title="My Arena"
    description="Your private study planner and focus tracker."
    primary-label="Add Task"
    help-tip="Plan tasks with #Subject 30m tags, then track study time."
    @primary="openQuickAdd"
  />
  ```
- **`<ef-section-card>`**: 16 px soft-rounded surface container (`title`, `description`, `icon`, `#header-actions`, `#default`).

## 2. Chips, Controls & Progress
- **`<ef-stat-chip>`**: Tabular-num stat pill (`label`, `value`, `icon`, `tone`: `neutral|success|warning|danger|info`, `clickable`, `active`).
- **`<ef-segmented>`**: Accessible single-select pill switcher (`options: [{ id, label, count?, icon? }]`, `v-model`).
- **`<ef-filter-chip>`**: Toggleable / removable filter pill (`label`, `active`, `removable`, `@click`, `@remove`).
- **`<ef-chip>`**: Subject or category chip (`label`, `color`, `icon`, `tone`).
- **`<ef-progress-ring>`**: Inline SVG completion ring (`percent`, `size`, `stroke`, `label`, `color`).
- **`<ef-tabs>`**: Horizontally scrollable pill tabs (`items: [{ id, label, icon }]`, `v-model`).

## 3. Progressive Disclosure & Inputs
- **`<ef-disclosure>`**: Collapsible `"More options"` disclosure with accessible `aria-expanded` trigger (`label`, `v-model:open`).
- **`<ef-sheet>`**: Responsive drawer — desktop side drawer (`>= 768px`), mobile bottom sheet (`< 768px`), Escape & backdrop dismiss (`open`, `title`, `subtitle`, `@close`).
- **`<ef-modal>`**: Existing centered confirmation/dialog modal ([EfModal.js](file:///Users/jatinchakrabarty/Downloads/WTC/static/components/EfModal.js)).
- **`<ef-date-pick>`**: Quick date chips (`Today`, `Tomorrow`, `Next week`) with expandable native date picker (`v-model`, `input-id`).
- **`<ef-file-pick>`**: Styled accessible upload button and drag-and-drop dropzone (`accept`, `label`, `hint`, `compact`, `@files`).
- **`<ef-icon-btn>`**: Touch-friendly icon button with tooltip & `aria-label` (`icon`, `label`, `tone`, `active`).

## 4. Feedback & States
- **`<ef-empty-state>`**: Inline SVG illustration (`< 3 KB`, `kind`: `tasks|notes|errors|exams|goals`), friendly benefit copy, optional primary CTA, and clickable `examples` chips.
- **`<ef-skeleton>`**: Reduced-motion-safe loading placeholder (`height`, `lines`).
- **Toast**: Global non-blocking notification via `store.toast(message, type, undoCallback?)`.

