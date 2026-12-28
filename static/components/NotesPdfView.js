/* Notes -> PDF Studio View (Lazy-loaded via #/notes-pdf) */

const NotesPdfView = (function () {
  "use strict";

  const TEMPLATE = `
  <div class="ef-notes-studio d-flex flex-column gap-2" @keydown.esc="closeTransientPopovers">
    <!-- Top Control Bar -->
    <header class="ef-notes-topbar ef-card p-2 p-md-3">
      <div class="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-2">
        <div class="d-flex align-items-center gap-2 flex-wrap">
            <h1 class="h5 mb-0 fw-bold d-flex align-items-center gap-2">
              <i class="bi bi-file-earmark-pdf text-danger" aria-hidden="true"></i>
              <span>Notes -&gt; PDF</span>
            </h1>
            <div class="position-relative d-inline-block">
              <button
                type="button"
                class="btn btn-sm ef-ghost-btn px-2"
                :aria-expanded="helpTipOpen ? 'true' : 'false'"
                aria-label="How Notes -> PDF works"
                title="How Notes -> PDF works"
                @click="helpTipOpen = !helpTipOpen"
              ><i class="bi bi-question-circle" aria-hidden="true"></i></button>
              <div v-if="helpTipOpen" class="ef-popover-card shadow-sm p-3" role="status">
                <div class="d-flex justify-content-between align-items-start gap-2">
                  <p class="small mb-0">Write or paste Markdown + KaTeX, pick a paper palette &amp; column layout, and click Export PDF to print cleanly.</p>
                  <button type="button" class="btn-close" aria-label="Close help tip" @click="helpTipOpen = false"></button>
                </div>
              </div>
            </div>
          <span
            id="notesPdfNameBadge"
            class="badge bg-primary-subtle text-primary-emphasis border fw-semibold text-truncate ef-notes-pdf-badge"
            title="Suggested filename when printing to PDF"
          >
            <i class="bi bi-file-pdf me-1" aria-hidden="true"></i>PDF: {{ docMeta.pdfFilename }}
          </span>
          <span class="small text-body-secondary" aria-live="polite">
            <span v-if="isRendering" class="badge text-bg-warning me-1" id="notesRenderingBadge">Rendering...</span>
            <span id="notesStatsLabel">{{ stats.words }} words | {{ stats.chars }} chars (~{{ stats.estimatedPages }} A4 {{ stats.estimatedPages === 1 ? 'page' : 'pages' }})</span>
          </span>
        </div>

        <div class="d-flex align-items-center gap-2 flex-wrap">
          <span class="small text-body-secondary" id="notesSaveStatus">{{ saveStatusLabel }}</span>
          <span class="small text-body-secondary" id="notesStorageLabel" title="Device draft storage used">
            <i class="bi bi-hdd me-1" aria-hidden="true"></i>{{ storageLabel }} ({{ drafts.length }}/50 drafts)
          </span>
        </div>
      </div>

      <!-- Row 2: Draft controls, Style controls, View controls, Primary actions -->
      <div class="d-flex flex-wrap align-items-center gap-2">
        <!-- Draft Selector & CRUD -->
        <div class="d-flex align-items-center gap-1 flex-wrap">
          <label for="notesDraftSelect" class="visually-hidden">Active Draft</label>
          <select
            id="notesDraftSelect"
            class="form-select form-select-sm ef-notes-select-draft"
            v-model="currentDraftId"
            @change="onSelectDraft"
            aria-label="Select draft"
          >
            <option v-for="d in drafts" :key="d.draftId" :value="d.draftId">
              {{ d.name }}
            </option>
          </select>
          <button type="button" class="btn btn-outline-primary btn-sm" @click="createNewDraft" id="notesNewDraftBtn" title="Create new draft">
            <i class="bi bi-plus-lg" aria-hidden="true"></i> New
          </button>
          <button type="button" class="btn btn-outline-secondary btn-sm" @click="openRenameModal" id="notesRenameDraftBtn" title="Rename draft" aria-label="Rename draft">
            <i class="bi bi-pencil" aria-hidden="true"></i>
          </button>
          <button type="button" class="btn btn-outline-secondary btn-sm" @click="duplicateCurrentDraft" id="notesDuplicateDraftBtn" title="Duplicate draft" aria-label="Duplicate draft">
            <i class="bi bi-copy" aria-hidden="true"></i>
          </button>
          <button type="button" class="btn btn-outline-danger btn-sm" @click="deleteModalOpen = true" id="notesDeleteDraftBtn" title="Delete draft" aria-label="Delete draft">
            <i class="bi bi-trash" aria-hidden="true"></i>
          </button>
        </div>

        <div class="vr d-none d-md-inline-block"></div>

        <!-- Palette & Density & Columns -->
        <div class="d-flex align-items-center gap-1 flex-wrap">
          <label for="notesPaletteSelect" class="small text-body-secondary mb-0">Palette</label>
          <select id="notesPaletteSelect" class="form-select form-select-sm w-auto" v-model="settings.palette" @change="persistSettings" aria-label="Palette">
            <option v-for="(cfg, key) in palettes" :key="key" :value="key">{{ cfg.label }}</option>
          </select>

          <label for="notesDensitySelect" class="small text-body-secondary mb-0 ms-1">Density</label>
          <select id="notesDensitySelect" class="form-select form-select-sm w-auto" v-model="settings.density" @change="persistSettings" aria-label="Density">
            <option v-for="(cfg, key) in densities" :key="key" :value="key">{{ cfg.label }}</option>
          </select>

          <button
            type="button"
            class="btn btn-sm"
            :class="settings.twoColumn ? 'btn-primary' : 'btn-outline-secondary'"
            @click="settings.twoColumn = !settings.twoColumn; persistSettings()"
            id="notesColumnsToggleBtn"
            :aria-pressed="settings.twoColumn ? 'true' : 'false'"
            title="Toggle 1-column or 2-column A4 paper layout"
          >
            <i class="bi bi-layout-split me-1" aria-hidden="true"></i>{{ settings.twoColumn ? '2-Col' : '1-Col' }}
          </button>
        </div>

        <!-- Layout Toggle (Desktop Split / Editor / Preview) -->
        <div class="btn-group btn-group-sm d-none d-lg-inline-flex" role="group" aria-label="Pane layout mode">
          <button
            type="button"
            class="btn"
            :class="settings.layout === 'split' ? 'btn-primary' : 'btn-outline-secondary'"
            :aria-pressed="settings.layout === 'split' ? 'true' : 'false'"
            @click="setLayout('split')"
            id="notesLayoutSplitBtn"
          >Split</button>
          <button
            type="button"
            class="btn"
            :class="settings.layout === 'editor' ? 'btn-primary' : 'btn-outline-secondary'"
            :aria-pressed="settings.layout === 'editor' ? 'true' : 'false'"
            @click="setLayout('editor')"
            id="notesLayoutEditorBtn"
          >Editor</button>
          <button
            type="button"
            class="btn"
            :class="settings.layout === 'preview' ? 'btn-primary' : 'btn-outline-secondary'"
            :aria-pressed="settings.layout === 'preview' ? 'true' : 'false'"
            @click="setLayout('preview')"
            id="notesLayoutPreviewBtn"
          >Preview</button>
        </div>

        <!-- Action Buttons -->
        <div class="d-flex align-items-center gap-1 flex-wrap ms-lg-auto position-relative">
          <input
            ref="mdFileInputRef"
            type="file"
            accept=".md,.markdown,.txt,text/markdown,text/plain"
            class="d-none"
            id="notesMdUploadInput"
            @change="onMdFilePicked"
          />
          <input
            ref="draftsImportInputRef"
            type="file"
            accept=".json,application/json"
            class="d-none"
            id="notesDraftsImportInput"
            @change="onImportDraftsPicked"
          />
          <input
            ref="imageUploadInputRef"
            type="file"
            accept="image/png,image/jpeg,image/webp,image/gif"
            class="d-none"
            id="notesImgUploadInput"
            @change="onImageFilePicked"
          />

          <button type="button" class="btn btn-outline-secondary btn-sm" @click="triggerMdUpload" id="notesUploadBtn">
            <i class="bi bi-upload me-1" aria-hidden="true"></i>Upload .md
          </button>
          <button type="button" class="btn btn-outline-secondary btn-sm" @click="downloadMarkdown" id="notesDownloadMdBtn">
            <i class="bi bi-download me-1" aria-hidden="true"></i>Download .md
          </button>
          <button type="button" class="btn btn-outline-secondary btn-sm" @click="loadSample" id="notesSampleBtn">
            <i class="bi bi-journal-code me-1" aria-hidden="true"></i>Load sample
          </button>

          <!-- Draft Backup Menu -->
          <div class="position-relative">
            <button
              type="button"
              class="btn btn-outline-secondary btn-sm"
              @click="backupMenuOpen = !backupMenuOpen; cleanupPopoverOpen = false"
              :aria-expanded="backupMenuOpen ? 'true' : 'false'"
              id="notesBackupMenuBtn"
            >
              <i class="bi bi-archive me-1" aria-hidden="true"></i>Drafts JSON
            </button>
            <div v-if="backupMenuOpen" class="ef-notes-popover card shadow p-2" role="dialog" aria-label="Draft JSON backup">
              <button type="button" class="btn btn-sm btn-outline-primary w-100 mb-1 text-start" @click="exportAllDraftsJson" id="notesExportJsonBtn">
                <i class="bi bi-box-arrow-up me-1" aria-hidden="true"></i>Export all drafts (JSON)
              </button>
              <button type="button" class="btn btn-sm btn-outline-secondary w-100 text-start" @click="triggerImportDrafts" id="notesImportJsonBtn">
                <i class="bi bi-box-arrow-in-down me-1" aria-hidden="true"></i>Import drafts (JSON)
              </button>
            </div>
          </div>

          <!-- Cleanup Options Popover -->
          <div class="position-relative">
            <button
              type="button"
              class="btn btn-outline-secondary btn-sm"
              @click="cleanupPopoverOpen = !cleanupPopoverOpen; backupMenuOpen = false"
              :aria-expanded="cleanupPopoverOpen ? 'true' : 'false'"
              id="notesCleanupBtn"
            >
              <i class="bi bi-magic me-1" aria-hidden="true"></i>Cleanup options
            </button>
            <div v-if="cleanupPopoverOpen" class="ef-notes-popover ef-notes-popover-wide card shadow p-3" role="dialog" aria-label="Cleanup options">
              <div class="d-flex justify-content-between align-items-center mb-2">
                <span class="fw-semibold small">Cleanup &amp; Auto-Format</span>
                <button type="button" class="btn btn-link btn-sm p-0" @click="resetCleanupOptions">Reset all ON</button>
              </div>
              <div class="d-flex flex-column gap-1">
                <label v-for="opt in cleanupDefs" :key="opt.key" class="form-check form-check-label small d-flex align-items-center gap-2 mb-0">
                  <input
                    type="checkbox"
                    class="form-check-input mt-0"
                    v-model="settings.cleanup[opt.key]"
                    @change="onCleanupOptionChange"
                  />
                  <span>{{ opt.label }}</span>
                </label>
              </div>
            </div>
          </div>

          <button
            type="button"
            class="btn btn-sm"
            :class="pageSetupOpen ? 'btn-info' : 'btn-outline-secondary'"
            @click="pageSetupOpen = !pageSetupOpen"
            :aria-expanded="pageSetupOpen ? 'true' : 'false'"
            id="notesPageSetupBtn"
          >
            <i class="bi bi-sliders2 me-1" aria-hidden="true"></i>Page Setup
          </button>

          <button type="button" class="btn btn-outline-primary btn-sm" @click="renderNow(true)" id="notesRenderBtn">
            <i class="bi bi-lightning-charge me-1" aria-hidden="true"></i>Render
          </button>
          <button type="button" class="btn btn-ef-primary btn-sm fw-semibold" @click="exportPdf" id="notesExportPdfBtn">
            <i class="bi bi-printer me-1" aria-hidden="true"></i>Export PDF
          </button>
          <button type="button" class="btn btn-outline-secondary btn-sm" @click="openInListen" id="notesListenBtn">
            <i class="bi bi-headphones me-1" aria-hidden="true"></i>Listen
          </button>
          <button
            type="button"
            class="btn btn-outline-success btn-sm"
            @click="openPrintInNewTab"
            id="notesOpenPrintTabBtn"
            title="Open isolated print view in a new tab"
          >
            <i class="bi bi-box-arrow-up-right" aria-hidden="true"></i>
            <span class="visually-hidden">Open print view in a new tab</span>
          </button>
        </div>
      </div>

      <!-- Page Setup Slide-over Sheet -->
      <ef-sheet :open="pageSetupOpen" title="PDF Page Setup" subtitle="Choose paper size, margins, typography, and optional headers or table of contents." @close="pageSetupOpen = false">
        <section id="notesPageSetupPanel" aria-label="PDF Page Setup">
          <div class="row g-3">
            <div class="col-6">
              <label for="psPaperSize" class="form-label small fw-semibold mb-1">Paper size</label>
              <select id="psPaperSize" class="form-select ef-touch-target" v-model="settings.printSettings.paperSize" @change="persistSettings">
                <option value="A4">A4</option>
                <option value="Letter">Letter</option>
              </select>
            </div>
            <div class="col-6">
              <label for="psOrientation" class="form-label small fw-semibold mb-1">Orientation</label>
              <select id="psOrientation" class="form-select ef-touch-target" v-model="settings.printSettings.orientation" @change="persistSettings">
                <option value="portrait">Portrait</option>
                <option value="landscape">Landscape</option>
              </select>
            </div>
            <div class="col-6">
              <label for="psMargins" class="form-label small fw-semibold mb-1">Margins</label>
              <select id="psMargins" class="form-select ef-touch-target" v-model.number="settings.printSettings.marginMm" @change="persistSettings">
                <option :value="8">8 mm (Tight)</option>
                <option :value="12">12 mm (Standard)</option>
                <option :value="18">18 mm (Wide)</option>
              </select>
            </div>
            <div class="col-6">
              <label for="psCodeTheme" class="form-label small fw-semibold mb-1">Print code theme</label>
              <select id="psCodeTheme" class="form-select ef-touch-target" v-model="settings.printSettings.printCodeTheme" @change="persistSettings">
                <option value="dark">Dark code cards</option>
                <option value="light">Light code cards</option>
              </select>
            </div>
            <div class="col-6">
              <label for="psBaseFont" class="form-label small fw-semibold mb-1">Base font</label>
              <select id="psBaseFont" class="form-select ef-touch-target" v-model="settings.printSettings.baseFont" @change="persistSettings">
                <option value="inter">Inter (Sans)</option>
                <option value="outfit">Outfit</option>
                <option value="serif">Serif (Academic)</option>
              </select>
            </div>
            <div class="col-6">
              <label for="psHeaderText" class="form-label small fw-semibold mb-1">Optional header</label>
              <input
                id="psHeaderText"
                type="text"
                class="form-control ef-touch-target"
                placeholder="Empty by default"
                maxlength="120"
                v-model="settings.printSettings.headerText"
                @change="persistSettings"
              />
            </div>
          </div>
          <div class="d-flex flex-column gap-2 mt-3 pt-3 border-top small">
            <label class="form-check form-check-label d-flex align-items-center gap-2 mb-0">
              <input type="checkbox" class="form-check-input mt-0" v-model="settings.printSettings.showFooter" @change="persistSettings" id="psShowFooter" />
              <span>Page X of Y footer (Chrome/Edge @page margin)</span>
            </label>
            <label class="form-check form-check-label d-flex align-items-center gap-2 mb-0">
              <input type="checkbox" class="form-check-input mt-0" v-model="settings.printSettings.includeToc" @change="persistSettings" id="psIncludeToc" />
              <span>Include Table of Contents (h1–h3)</span>
            </label>
            <label class="form-check form-check-label d-flex align-items-center gap-2 mb-0">
              <input type="checkbox" class="form-check-input mt-0" v-model="settings.printSettings.includeTitleBlock" @change="persistSettings" id="psIncludeTitleBlock" />
              <span>Include title block</span>
            </label>
            <label class="form-check form-check-label d-flex align-items-center gap-2 mb-0">
              <input type="checkbox" class="form-check-input mt-0" v-model="settings.printSettings.printBackgrounds" @change="persistSettings" id="psPrintBackgrounds" />
              <span>Print backgrounds &amp; callout tints</span>
            </label>
          </div>
          <div class="mt-3 pt-2 border-top">
            <button type="button" class="btn btn-outline-primary btn-sm ef-touch-target" @click="openPrintInNewTab" id="notesOpenPrintTabTextBtn">
              <i class="bi bi-box-arrow-up-right me-1" aria-hidden="true"></i>Open print view in a new tab
            </button>
          </div>
        </section>
      </ef-sheet>

      <!-- Notices -->
      <div v-if="remoteImagesBlocked" class="alert alert-warning py-1 px-2 mt-2 mb-0 small d-flex align-items-center justify-content-between" role="alert" id="notesRemoteImageNotice">
        <span><i class="bi bi-shield-exclamation me-1" aria-hidden="true"></i>Remote images are not loaded; paste or upload the image instead.</span>
        <button type="button" class="btn-close btn-close-sm" aria-label="Dismiss remote image warning" @click="remoteImagesBlocked = false"></button>
      </div>
      <div class="d-lg-none small text-body-secondary mt-2" id="notesMobilePrintHint">
        <i class="bi bi-phone me-1" aria-hidden="true"></i>Phone / tablet PDF export: choose <strong>Save as PDF</strong> in the print dialog (iPhone: Share -&gt; Save to Files).
      </div>
    </header>

    <!-- Mobile <992px Edit | Preview Tabs -->
    <div class="d-flex d-lg-none gap-2" role="tablist" aria-label="Notes studio view">
      <button
        type="button"
        role="tab"
        class="btn flex-fill"
        :class="mobileTab === 'edit' ? 'btn-primary' : 'btn-outline-secondary'"
        :aria-selected="mobileTab === 'edit' ? 'true' : 'false'"
        @click="mobileTab = 'edit'"
        id="notesMobileEditTab"
      >
        <i class="bi bi-pencil-square me-1" aria-hidden="true"></i>Edit
      </button>
      <button
        type="button"
        role="tab"
        class="btn flex-fill"
        :class="mobileTab === 'preview' ? 'btn-primary' : 'btn-outline-secondary'"
        :aria-selected="mobileTab === 'preview' ? 'true' : 'false'"
        @click="switchToMobilePreview"
        id="notesMobilePreviewTab"
      >
        <i class="bi bi-eye me-1" aria-hidden="true"></i>Preview
      </button>
    </div>

    <!-- Main Studio Split / Single Panes -->
    <div class="ef-notes-workspace" :class="'ef-notes-layout-' + settings.layout">
      <!-- Editor Pane -->
      <section
        class="ef-notes-editor-pane ef-card p-0 d-flex flex-column"
        :class="{
          'ef-pane-hidden-desktop': settings.layout === 'preview',
          'ef-pane-hidden-mobile': mobileTab !== 'edit',
          'ef-notes-drop-active': isDraggingFile
        }"
        aria-label="Markdown editor"
        @dragenter.prevent="onEditorDragEnter"
        @dragover.prevent="isDraggingFile = true"
        @dragleave.prevent="onEditorDragLeave"
        @drop.prevent="onEditorDrop"
      >
        <!-- Formatting Toolbar -->
        <div class="ef-notes-toolbar d-flex flex-wrap align-items-center gap-1 p-2 border-bottom">
          <button type="button" class="btn btn-sm btn-outline-secondary" @click="applyWrap('**', '**', 'bold text')" title="Bold (Ctrl/Cmd+B)" aria-label="Bold">
            <i class="bi bi-type-bold" aria-hidden="true"></i>
          </button>
          <button type="button" class="btn btn-sm btn-outline-secondary" @click="applyWrap('*', '*', 'italic text')" title="Italic (Ctrl/Cmd+I)" aria-label="Italic">
            <i class="bi bi-type-italic" aria-hidden="true"></i>
          </button>
          <button type="button" class="btn btn-sm btn-outline-secondary" @click="applyLink" title="Link (Ctrl/Cmd+K)" aria-label="Insert link">
            <i class="bi bi-link-45deg" aria-hidden="true"></i>
          </button>
          <button type="button" class="btn btn-sm btn-outline-secondary" @click="applyWrap('\`', '\`', 'code')" title="Inline code" aria-label="Inline code">
            <i class="bi bi-code" aria-hidden="true"></i>
          </button>
          <div class="vr mx-1"></div>
          <button type="button" class="btn btn-sm btn-outline-secondary" @click="insertLinePrefix('# ')" title="Heading 1">H1</button>
          <button type="button" class="btn btn-sm btn-outline-secondary" @click="insertLinePrefix('## ')" title="Heading 2">H2</button>
          <button type="button" class="btn btn-sm btn-outline-secondary" @click="insertLinePrefix('### ')" title="Heading 3">H3</button>
          <button type="button" class="btn btn-sm btn-outline-secondary" @click="insertLinePrefix('- ')" title="Bullet list" aria-label="Bullet list">
            <i class="bi bi-list-ul" aria-hidden="true"></i>
          </button>
          <button type="button" class="btn btn-sm btn-outline-secondary" @click="insertLinePrefix('- [ ] ')" title="Task checklist" aria-label="Task checklist">
            <i class="bi bi-check2-square" aria-hidden="true"></i>
          </button>
          <div class="vr mx-1"></div>
          <button type="button" class="btn btn-sm btn-outline-secondary" @click="insertSnippet('\\n\`\`\`python\\n# code here\\n\`\`\`\\n')" title="Code block" aria-label="Code block">
            <i class="bi bi-code-square" aria-hidden="true"></i>
          </button>
          <button type="button" class="btn btn-sm btn-outline-secondary" @click="insertSnippet('\\n$$\\nE = mc^2\\n$$\\n')" title="Display math" aria-label="Math block">
            &#931;
          </button>
          <button type="button" class="btn btn-sm btn-outline-secondary" @click="insertSnippet('\\n| Column A | Column B |\\n| :--- | :--- |\\n| Value 1 | Value 2 |\\n')" title="Table" aria-label="Insert table">
            <i class="bi bi-table" aria-hidden="true"></i>
          </button>
          <button type="button" class="btn btn-sm btn-outline-secondary" @click="insertSnippet('\\n> [!NOTE]\\n> Key point here.\\n')" title="Callout note">Note</button>
          <button type="button" class="btn btn-sm btn-outline-secondary" @click="insertSnippet('\\n> [!TIP]\\n> Strategy tip here.\\n')" title="Callout tip">Tip</button>
          <button type="button" class="btn btn-sm btn-outline-secondary" @click="insertSnippet('\\n> [!WARNING]\\n> Common trap here.\\n')" title="Callout warning">Trap</button>
          <button type="button" class="btn btn-sm btn-outline-secondary" @click="insertSnippet('\\n<!-- pagebreak -->\\n')" title="Page break" aria-label="Insert page break">
            <i class="bi bi-scissors" aria-hidden="true"></i> Break
          </button>
          <button type="button" class="btn btn-sm btn-outline-secondary" @click="triggerImageUpload" title="Insert image from device" aria-label="Insert image" id="notesInsertImgBtn">
            <i class="bi bi-image" aria-hidden="true"></i>
          </button>

          <label class="form-check form-check-label small d-flex align-items-center gap-1 ms-auto mb-0" title="Sync editor and preview scroll">
            <input type="checkbox" class="form-check-input mt-0" v-model="settings.scrollSync" @change="persistSettings" id="notesScrollSyncCheck" />
            <span>Sync scroll</span>
          </label>
        </div>

        <label for="notesMdInput" class="visually-hidden">Markdown source input</label>
        <textarea
          ref="editorRef"
          id="notesMdInput"
          class="ef-notes-textarea flex-grow-1"
          v-model="rawMarkdown"
          @input="onMarkdownInput"
          @keydown="onEditorKeydown"
          @paste="onEditorPaste"
          @scroll="onEditorScroll"
          placeholder="Type, paste, or drop Markdown (.md/.markdown/.txt) or images here... Shortcuts: Ctrl/Cmd+B, I, K, S, P"
        ></textarea>
      </section>

      <!-- Always-Light Paper Preview Pane -->
      <section
        ref="previewWrapperRef"
        class="ef-notes-preview-wrapper ef-card p-2 p-md-3"
        :class="{
          'ef-pane-hidden-desktop': settings.layout === 'editor',
          'ef-pane-hidden-mobile': mobileTab !== 'preview'
        }"
        aria-label="Live A4 paper preview"
        @scroll="onPreviewScroll"
      >
        <div
          class="ef-notes-paper"
          :data-theme="settings.palette"
          :data-size="settings.density"
        >
          <div
            ref="paperRootRef"
            id="notesDocumentRoot"
            class="ef-notes-paper-content"
            :class="{ 'two-column': settings.twoColumn }"
          ></div>
        </div>
      </section>
    </div>

    <!-- Rename Draft Modal -->
    <ef-modal :open="renameModalOpen" title="Rename Draft" @close="renameModalOpen = false">
      <form @submit.prevent="confirmRename">
        <label for="notesRenameInput" class="form-label small fw-semibold">Draft name</label>
        <input
          id="notesRenameInput"
          type="text"
          class="form-control mb-3"
          maxlength="140"
          v-model="renameValue"
          required
        />
        <div class="d-flex justify-content-end gap-2">
          <button type="button" class="btn btn-outline-secondary btn-sm" @click="renameModalOpen = false">Cancel</button>
          <button type="submit" class="btn btn-primary btn-sm" id="notesRenameConfirmBtn">Save Name</button>
        </div>
      </form>
    </ef-modal>

    <!-- Delete Confirm Modal -->
    <ef-modal :open="deleteModalOpen" title="Delete Draft?" @close="deleteModalOpen = false">
      <p class="small mb-3">
        Delete <strong>{{ currentDraftName }}</strong> from this device? You can undo right after deleting.
      </p>
      <div class="d-flex justify-content-end gap-2">
        <button type="button" class="btn btn-outline-secondary btn-sm" @click="deleteModalOpen = false">Cancel</button>
        <button type="button" class="btn btn-danger btn-sm" @click="confirmDeleteDraft" id="notesDeleteConfirmBtn">Delete</button>
      </div>
    </ef-modal>

    <!-- Upload / Sample Non-Empty Choice Modal -->
    <ef-modal :open="importChoiceModal.open" :title="importChoiceModal.title || 'Import Notes'" @close="importChoiceModal.open = false">
      <p class="small mb-3">
        Your current draft has existing text. How would you like to load <strong>{{ importChoiceModal.proposedName }}</strong>?
      </p>
      <div class="d-flex flex-wrap justify-content-end gap-2">
        <button type="button" class="btn btn-outline-secondary btn-sm" @click="importChoiceModal.open = false">Cancel</button>
        <button type="button" class="btn btn-outline-primary btn-sm" @click="resolveImportChoice('append')" id="notesImportAppendBtn">Append</button>
        <button type="button" class="btn btn-primary btn-sm" @click="resolveImportChoice('new')" id="notesImportNewBtn">New draft</button>
        <button type="button" class="btn btn-warning btn-sm" @click="resolveImportChoice('replace')" id="notesImportReplaceBtn">Replace</button>
      </div>
    </ef-modal>
  </div>
  `;

  let _hljsPromise = null;
  let _mermaidPromise = null;

  function ensureHljsLoaded(themeName) {
    const cssHref = themeName === "light" ? "/static/vendor/hljs-github.min.css" : "/static/vendor/hljs-github-dark.min.css";
    let linkEl = document.getElementById("ef-notes-hljs-css");
    if (!linkEl) {
      linkEl = document.createElement("link");
      linkEl.id = "ef-notes-hljs-css";
      linkEl.rel = "stylesheet";
      document.head.appendChild(linkEl);
    }
    if (linkEl.getAttribute("href") !== cssHref) {
      linkEl.setAttribute("href", cssHref);
    }
    if (window.hljs) return Promise.resolve(window.hljs);
    if (_hljsPromise) return _hljsPromise;
    _hljsPromise = new Promise((resolve) => {
      const sc = document.createElement("script");
      sc.src = "/static/vendor/highlight.min.js";
      sc.async = true;
      sc.onload = () => resolve(window.hljs || null);
      sc.onerror = () => resolve(null);
      document.head.appendChild(sc);
    });
    return _hljsPromise;
  }

  function ensureMermaidLoaded() {
    if (window.mermaid) return Promise.resolve(window.mermaid);
    if (_mermaidPromise) return _mermaidPromise;
    _mermaidPromise = new Promise((resolve) => {
      const sc = document.createElement("script");
      sc.src = "/static/vendor/mermaid.min.js";
      sc.async = true;
      sc.onload = () => {
        try {
          if (window.mermaid && typeof window.mermaid.initialize === "function") {
            window.mermaid.initialize({
              startOnLoad: false,
              securityLevel: "strict",
              theme: "neutral",
              themeVariables: {
                primaryColor: "#eff6ff",
                primaryTextColor: "#0f172a",
                primaryBorderColor: "#3b82f6",
                lineColor: "#475569",
                secondaryColor: "#f0fdf4",
                tertiaryColor: "#f8fafc",
              },
            });
          }
        } catch (_) {}
        resolve(window.mermaid || null);
      };
      sc.onerror = () => resolve(null);
      document.head.appendChild(sc);
    });
    return _mermaidPromise;
  }

  function formatBytesLabel(bytes) {
    const b = Number(bytes || 0);
    if (b < 1024) return `${b} B`;
    if (b < 1024 * 1024) return `${(b / 1024).toFixed(1)} KB`;
    return `${(b / (1024 * 1024)).toFixed(2)} MB`;
  }

  function nextDraftId() {
    return `d_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
  }

  return {
    name: "NotesPdfView",
    template: TEMPLATE,
    setup() {
      const { ref, reactive, computed, watch, onMounted, onBeforeUnmount, nextTick } = Vue;
      const NP = window.NotesPipeline;

      const editorRef = ref(null);
      const previewWrapperRef = ref(null);
      const paperRootRef = ref(null);
      const mdFileInputRef = ref(null);
      const draftsImportInputRef = ref(null);
      const imageUploadInputRef = ref(null);

      const drafts = ref([]);
      const currentDraftId = ref("");
      const rawMarkdown = ref("");
      const storageBytes = ref(0);
      const isRendering = ref(false);
      const saveStatusLabel = ref("Saved");
      const remoteImagesBlocked = ref(false);
      const isDraggingFile = ref(false);
      const mobileTab = ref("edit");
      const helpTipOpen = ref(false);
      const pageSetupOpen = ref(false);
      const cleanupPopoverOpen = ref(false);
      const backupMenuOpen = ref(false);
      const renameModalOpen = ref(false);
      const renameValue = ref("");
      const deleteModalOpen = ref(false);
      const importChoiceModal = reactive({
        open: false,
        title: "Import Markdown Notes",
        proposedName: "",
        content: "",
      });

      const settings = reactive({
        palette: "navy",
        density: "medium",
        twoColumn: true,
        layout: "split",
        scrollSync: true,
        cleanup: Object.assign({}, NP.DEFAULT_CLEANUP_OPTIONS),
        printSettings: Object.assign({}, NP.DEFAULT_PRINT_SETTINGS),
      });

      const palettes = NP.PALETTES;
      const densities = NP.DENSITIES;
      const cleanupDefs = NP.CLEANUP_OPTION_DEFS;

      const userId = computed(() => Number(store.user?.id || 0));
      const stats = computed(() => NP.computeStats(rawMarkdown.value, settings.density));
      const docMeta = computed(() => NP.extractDocMeta(rawMarkdown.value));
      const storageLabel = computed(() => formatBytesLabel(storageBytes.value));
      const currentDraft = computed(() => drafts.value.find((d) => d.draftId === currentDraftId.value) || null);
      const currentDraftName = computed(() => (currentDraft.value ? currentDraft.value.name : "Default Note"));

      let autosaveTimer = null;
      let renderDebounceTimer = null;
      let renderRunToken = 0;
      let syncingScrollSource = null;
      let mermaidSeq = 0;

      function closeTransientPopovers() {
        cleanupPopoverOpen.value = false;
        backupMenuOpen.value = false;
      }

      async function refreshStorageBytes() {
        if (!userId.value) return;
        storageBytes.value = await localDb.getNotesStorageBytes(userId.value);
      }

      async function persistSettings() {
        if (!userId.value) return;
        await localDb.setNotesPref(userId.value, "studio_settings", {
          palette: settings.palette,
          density: settings.density,
          twoColumn: Boolean(settings.twoColumn),
          layout: settings.layout,
          scrollSync: Boolean(settings.scrollSync),
          cleanup: Object.assign({}, settings.cleanup),
          printSettings: Object.assign({}, settings.printSettings),
        });
      }

      async function loadUserSettings() {
        if (!userId.value) return;
        const saved = await localDb.getNotesPref(userId.value, "studio_settings");
        if (saved && typeof saved === "object") {
          if (NP.PALETTES[saved.palette]) settings.palette = saved.palette;
          if (NP.DENSITIES[saved.density]) settings.density = saved.density;
          if (typeof saved.twoColumn === "boolean") settings.twoColumn = saved.twoColumn;
          if (["split", "editor", "preview"].includes(saved.layout)) settings.layout = saved.layout;
          if (typeof saved.scrollSync === "boolean") settings.scrollSync = saved.scrollSync;
          if (saved.cleanup && typeof saved.cleanup === "object") {
            settings.cleanup = NP.resolveCleanupOptions(saved.cleanup);
          }
          if (saved.printSettings && typeof saved.printSettings === "object") {
            settings.printSettings = Object.assign({}, NP.DEFAULT_PRINT_SETTINGS, saved.printSettings);
          }
        }
      }

      async function saveCurrentDraftNow() {
        if (autosaveTimer) {
          clearTimeout(autosaveTimer);
          autosaveTimer = null;
        }
        if (!userId.value || !currentDraftId.value) return;
        const existing = currentDraft.value;
        const nextName = existing ? existing.name : "Default Note";
        try {
          const saved = await localDb.saveNotesDraft(userId.value, {
            draftId: currentDraftId.value,
            name: nextName,
            content: rawMarkdown.value,
            createdAt: existing ? existing.createdAt : Date.now(),
            updatedAt: Date.now(),
          });
          const idx = drafts.value.findIndex((d) => d.draftId === saved.draftId);
          if (idx >= 0) drafts.value[idx] = saved;
          else drafts.value.unshift(saved);
          await localDb.setNotesPref(userId.value, "lastDraftId", saved.draftId);
          await refreshStorageBytes();
          saveStatusLabel.value = "Saved";
        } catch (err) {
          saveStatusLabel.value = "Save failed";
          store.toast(err.message || "Failed to save draft.", "danger");
        }
      }

      function scheduleAutosave() {
        saveStatusLabel.value = "Saving...";
        if (autosaveTimer) clearTimeout(autosaveTimer);
        autosaveTimer = setTimeout(() => {
          saveCurrentDraftNow();
        }, 500);
      }

      async function loadUserDrafts() {
        if (!userId.value) return;
        let list = await localDb.listNotesDrafts(userId.value);
        if (!list.length) {
          const starter = await localDb.saveNotesDraft(userId.value, {
            draftId: nextDraftId(),
            name: "Default Note",
            content: "",
            createdAt: Date.now(),
            updatedAt: Date.now(),
          });
          list = [starter];
        }
        drafts.value = list;
        const lastId = await localDb.getNotesPref(userId.value, "lastDraftId");
        const found = list.find((d) => d.draftId === lastId) || list[0];
        currentDraftId.value = found.draftId;
        rawMarkdown.value = found.content || "";
        await refreshStorageBytes();
        renderNow(true);
      }

      async function onSelectDraft() {
        if (!currentDraftId.value) return;
        const chosen = drafts.value.find((d) => d.draftId === currentDraftId.value);
        if (!chosen) return;
        rawMarkdown.value = chosen.content || "";
        await localDb.setNotesPref(userId.value, "lastDraftId", chosen.draftId);
        renderNow(true);
      }

      async function createNewDraft() {
        if (!userId.value) return;
        try {
          await saveCurrentDraftNow();
          const num = drafts.value.length + 1;
          const created = await localDb.saveNotesDraft(userId.value, {
            draftId: nextDraftId(),
            name: `Untitled Notes ${num}`,
            content: "",
            createdAt: Date.now(),
            updatedAt: Date.now(),
          });
          drafts.value.unshift(created);
          currentDraftId.value = created.draftId;
          rawMarkdown.value = "";
          await localDb.setNotesPref(userId.value, "lastDraftId", created.draftId);
          await refreshStorageBytes();
          renderNow(true);
        } catch (err) {
          store.toast(err.message || "Could not create draft.", "warning");
        }
      }

      function openRenameModal() {
        renameValue.value = currentDraftName.value;
        renameModalOpen.value = true;
      }

      async function confirmRename() {
        const trimmed = String(renameValue.value || "").trim();
        if (!trimmed || !currentDraft.value) return;
        try {
          const updated = await localDb.saveNotesDraft(userId.value, {
            draftId: currentDraft.value.draftId,
            name: trimmed,
            content: rawMarkdown.value,
            createdAt: currentDraft.value.createdAt,
            updatedAt: Date.now(),
          });
          const idx = drafts.value.findIndex((d) => d.draftId === updated.draftId);
          if (idx >= 0) drafts.value[idx] = updated;
          renameModalOpen.value = false;
          await refreshStorageBytes();
        } catch (err) {
          store.toast(err.message || "Rename failed.", "danger");
        }
      }

      async function duplicateCurrentDraft() {
        if (!userId.value || !currentDraft.value) return;
        try {
          await saveCurrentDraftNow();
          const copy = await localDb.saveNotesDraft(userId.value, {
            draftId: nextDraftId(),
            name: `${currentDraft.value.name} (Copy)`,
            content: rawMarkdown.value,
            createdAt: Date.now(),
            updatedAt: Date.now(),
          });
          drafts.value.unshift(copy);
          currentDraftId.value = copy.draftId;
          await localDb.setNotesPref(userId.value, "lastDraftId", copy.draftId);
          await refreshStorageBytes();
          store.toast("Draft duplicated.", "success");
        } catch (err) {
          store.toast(err.message || "Could not duplicate draft.", "warning");
        }
      }

      async function confirmDeleteDraft() {
        if (!userId.value || !currentDraft.value) return;
        const snapshot = Object.assign({}, currentDraft.value);
        deleteModalOpen.value = false;
        await localDb.deleteNotesDraft(userId.value, snapshot.draftId);
        drafts.value = drafts.value.filter((d) => d.draftId !== snapshot.draftId);
        if (!drafts.value.length) {
          const fresh = await localDb.saveNotesDraft(userId.value, {
            draftId: nextDraftId(),
            name: "Default Note",
            content: "",
            createdAt: Date.now(),
            updatedAt: Date.now(),
          });
          drafts.value = [fresh];
        }
        currentDraftId.value = drafts.value[0].draftId;
        rawMarkdown.value = drafts.value[0].content || "";
        await localDb.setNotesPref(userId.value, "lastDraftId", currentDraftId.value);
        await refreshStorageBytes();
        renderNow(true);

        store.toast(`Deleted "${snapshot.name}".`, "info", async () => {
          try {
            const restored = await localDb.saveNotesDraft(userId.value, snapshot);
            const idx = drafts.value.findIndex((d) => d.draftId === restored.draftId);
            if (idx >= 0) drafts.value[idx] = restored;
            else drafts.value.unshift(restored);
            currentDraftId.value = restored.draftId;
            rawMarkdown.value = restored.content || "";
            await localDb.setNotesPref(userId.value, "lastDraftId", restored.draftId);
            await refreshStorageBytes();
            renderNow(true);
          } catch (err) {
            store.toast(err.message || "Could not restore draft.", "warning");
          }
        });
      }

      async function hydrateRenderedDom(rootEl, token) {
        if (!rootEl || token !== renderRunToken) return;
        NP.processCallouts(rootEl);

        // Resolve device-local img:KEY images from IndexedDB
        const imgs = Array.from(rootEl.querySelectorAll("img"));
        for (const img of imgs) {
          if (token !== renderRunToken) return;
          const src = img.getAttribute("src") || "";
          if (src.startsWith("img:")) {
            const key = src.slice(4);
            img.setAttribute("data-notes-img-key", key);
            const url = await localDb.getNotesImageUrl(userId.value, key);
            if (url && token === renderRunToken) {
              img.setAttribute("src", url);
            }
          }
        }

        // Lazy syntax highlighting (excluding mermaid)
        const codeNodes = Array.from(rootEl.querySelectorAll("pre code")).filter(
          (el) => !el.classList.contains("language-mermaid") && !el.classList.contains("lang-mermaid")
        );
        if (codeNodes.length > 0) {
          const hljs = await ensureHljsLoaded("dark");
          if (hljs && token === renderRunToken) {
            codeNodes.forEach((block) => {
              try { hljs.highlightElement(block); } catch (_) {}
            });
          }
        }

        // Lazy Mermaid rendering (strict + neutral + DOMPurify SVG)
        const mermaidNodes = Array.from(rootEl.querySelectorAll(".ef-mermaid-pending"));
        if (mermaidNodes.length > 0) {
          const mermaid = await ensureMermaidLoaded();
          if (mermaid && token === renderRunToken) {
            for (const box of mermaidNodes) {
              if (token !== renderRunToken) return;
              const codeEl = box.querySelector("code");
              const diagramSrc = (codeEl?.textContent || "").trim();
              if (!diagramSrc) continue;
              const diagramId = `ef-notes-mmd-${++mermaidSeq}`;
              try {
                const res = await mermaid.render(diagramId, diagramSrc);
                const svgRaw = res && res.svg ? String(res.svg) : "";
                if (svgRaw && window.DOMPurify) {
                  const cleanSvg = window.DOMPurify.sanitize(svgRaw, {
                    USE_PROFILES: { svg: true, svgFilters: true },
                    ADD_TAGS: ["foreignObject"],
                    FORBID_TAGS: ["script", "style", "iframe", "object", "embed"],
                  });
                  const svgDoc = new DOMParser().parseFromString(cleanSvg, "text/html");
                  const outWrap = document.createElement("div");
                  outWrap.className = "ef-mermaid-rendered";
                  Array.from(svgDoc.body.childNodes).forEach((child) => {
                    outWrap.appendChild(document.importNode(child, true));
                  });
                  box.replaceWith(outWrap);
                }
              } catch (_) {
                // Keep code block intact cleanly on diagram syntax error
              }
            }
          }
        }
      }

      async function renderNow(immediate) {
        if (!paperRootRef.value) return;
        if (renderDebounceTimer) {
          clearTimeout(renderDebounceTimer);
          renderDebounceTimer = null;
        }
        const rootEl = paperRootRef.value;
        const token = ++renderRunToken;
        const mdText = rawMarkdown.value || "";

        if (!mdText.trim()) {
          isRendering.value = false;
          remoteImagesBlocked.value = false;
          const emptyDiv = document.createElement("div");
          emptyDiv.className = "ef-notes-empty-placeholder";
          emptyDiv.textContent = "Type, paste, or upload Markdown on the left to preview formatted PDF pages.";
          rootEl.replaceChildren(emptyDiv);
          return;
        }

        if (!window.katex && /\$\$|\\\(|\\\[|\$[^\s$][^$]*\$/.test(mdText) && window.EfVendor?.ensureKatex) {
          await window.EfVendor.ensureKatex().catch(() => {});
          if (token !== renderRunToken) return;
        }

        const result = NP.renderMarkdownToCleanHtml(
          mdText,
          { marked: window.marked, DOMPurify: window.DOMPurify, katex: window.katex },
          { density: settings.density, cleanup: settings.cleanup }
        );
        remoteImagesBlocked.value = result.blockedRemoteImages.length > 0;

        const parsedDoc = new DOMParser().parseFromString(result.html, "text/html");
        const nodes = Array.from(parsedDoc.body.childNodes).map((n) => document.importNode(n, true));

        // Chunk large documents so the UI stays responsive
        if (!immediate && nodes.length > 45) {
          isRendering.value = true;
          rootEl.replaceChildren();
          const CHUNK = 30;
          let idx = 0;
          await new Promise((resolve) => {
            function pump() {
              if (token !== renderRunToken) {
                resolve();
                return;
              }
              const frag = document.createDocumentFragment();
              const end = Math.min(idx + CHUNK, nodes.length);
              while (idx < end) {
                frag.appendChild(nodes[idx]);
                idx += 1;
              }
              rootEl.appendChild(frag);
              if (idx < nodes.length) {
                if (typeof requestIdleCallback === "function") {
                  requestIdleCallback(pump, { timeout: 60 });
                } else {
                  requestAnimationFrame(pump);
                }
              } else {
                resolve();
              }
            }
            requestAnimationFrame(pump);
          });
          if (token !== renderRunToken) return;
        } else {
          rootEl.replaceChildren(...nodes);
        }

        await hydrateRenderedDom(rootEl, token);
        if (token === renderRunToken) {
          isRendering.value = false;
        }
      }

      function scheduleRender() {
        if (renderDebounceTimer) clearTimeout(renderDebounceTimer);
        renderDebounceTimer = setTimeout(() => {
          renderNow(false);
        }, 300);
      }

      function onMarkdownInput() {
        scheduleAutosave();
        scheduleRender();
      }

      function onCleanupOptionChange() {
        persistSettings();
        renderNow(true);
      }

      function resetCleanupOptions() {
        settings.cleanup = Object.assign({}, NP.DEFAULT_CLEANUP_OPTIONS);
        persistSettings();
        renderNow(true);
      }

      function setLayout(mode) {
        settings.layout = mode;
        persistSettings();
      }

      function switchToMobilePreview() {
        mobileTab.value = "preview";
        nextTick(() => renderNow(true));
      }

      async function handleMarkdownTextLoad(rawText, sourceName) {
        const cleanText = NP.stripBom(rawText);
        if (NP.utf8ByteLength(cleanText) > NP.MAX_NOTES_BYTES) {
          store.toast("File exceeds the 2 MB limit.", "danger");
          return;
        }
        const headingTitle = NP.extractTitleFromMarkdown(cleanText, "");
        const fallbackName = String(sourceName || "Imported Notes").replace(/\.(md|markdown|txt)$/i, "").trim() || "Imported Notes";
        const proposedName = headingTitle || fallbackName;

        if (rawMarkdown.value.trim().length > 0) {
          importChoiceModal.title = "Import Markdown Notes";
          importChoiceModal.proposedName = proposedName;
          importChoiceModal.content = cleanText;
          importChoiceModal.open = true;
          return;
        }

        rawMarkdown.value = cleanText;
        if (currentDraft.value && /^(Default Note|Untitled Notes)/i.test(currentDraft.value.name)) {
          currentDraft.value.name = proposedName;
        }
        await saveCurrentDraftNow();
        renderNow(true);
      }

      async function resolveImportChoice(action) {
        const incoming = importChoiceModal.content;
        const proposedName = importChoiceModal.proposedName || "Imported Notes";
        importChoiceModal.open = false;

        if (action === "replace") {
          rawMarkdown.value = incoming;
          if (currentDraft.value) currentDraft.value.name = proposedName;
          await saveCurrentDraftNow();
          renderNow(true);
        } else if (action === "append") {
          rawMarkdown.value = `${rawMarkdown.value.replace(/\s+$/, "")}\n\n${incoming}`;
          await saveCurrentDraftNow();
          renderNow(true);
        } else if (action === "new") {
          try {
            await saveCurrentDraftNow();
            const created = await localDb.saveNotesDraft(userId.value, {
              draftId: nextDraftId(),
              name: proposedName,
              content: incoming,
              createdAt: Date.now(),
              updatedAt: Date.now(),
            });
            drafts.value.unshift(created);
            currentDraftId.value = created.draftId;
            rawMarkdown.value = incoming;
            await localDb.setNotesPref(userId.value, "lastDraftId", created.draftId);
            await refreshStorageBytes();
            renderNow(true);
          } catch (err) {
            store.toast(err.message || "Could not create new draft.", "warning");
          }
        }
      }

      function triggerMdUpload() {
        mdFileInputRef.value?.click();
      }

      async function onMdFilePicked(ev) {
        const file = ev.target?.files?.[0];
        if (ev.target) ev.target.value = "";
        if (!file) return;
        if (!/\.(md|markdown|txt)$/i.test(file.name)) {
          store.toast("Please choose a .md, .markdown, or .txt file.", "warning");
          return;
        }
        if (file.size > NP.MAX_NOTES_BYTES) {
          store.toast("File exceeds the 2 MB limit.", "danger");
          return;
        }
        const text = await file.text();
        await handleMarkdownTextLoad(text, file.name);
      }

      function downloadMarkdown() {
        const blob = new Blob([rawMarkdown.value || ""], { type: "text/markdown;charset=utf-8" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `${docMeta.value.title || "Study-Notes"}.md`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
      }

      function loadSample() {
        if (!rawMarkdown.value.trim()) {
          rawMarkdown.value = NP.SAMPLE_NOTES;
          if (currentDraft.value && /^(Default Note|Untitled Notes)/i.test(currentDraft.value.name)) {
            currentDraft.value.name = NP.extractTitleFromMarkdown(NP.SAMPLE_NOTES, "Sample Notes");
          }
          saveCurrentDraftNow();
          renderNow(true);
          return;
        }
        importChoiceModal.title = "Load Sample Notes";
        importChoiceModal.proposedName = "Stochastic Calculus & Neural Optimization Sheet";
        importChoiceModal.content = NP.SAMPLE_NOTES;
        importChoiceModal.open = true;
      }

      async function exportAllDraftsJson() {
        backupMenuOpen.value = false;
        await saveCurrentDraftNow();
        const payload = await localDb.exportAllNotesDrafts(userId.value);
        const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `examforge-notes-drafts-${new Date().toISOString().slice(0, 10)}.json`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
      }

      function triggerImportDrafts() {
        backupMenuOpen.value = false;
        draftsImportInputRef.value?.click();
      }

      async function onImportDraftsPicked(ev) {
        const file = ev.target?.files?.[0];
        if (ev.target) ev.target.value = "";
        if (!file) return;
        try {
          const parsed = JSON.parse(await file.text());
          const res = await localDb.importNotesDrafts(userId.value, parsed);
          await loadUserDrafts();
          store.toast(`Imported ${res.imported} draft(s)${res.skipped ? `, skipped ${res.skipped}` : ""}.`, "success");
        } catch (err) {
          store.toast(err.message || "Invalid drafts JSON file.", "danger");
        }
      }

      async function storeImageAndInsert(fileOrBlob, altLabel) {
        if (!fileOrBlob || !userId.value) return;
        if (!/^image\/(png|jpeg|jpg|webp|gif)$/i.test(fileOrBlob.type || "")) {
          store.toast("Only PNG, JPEG, WebP, or GIF images are supported.", "warning");
          return;
        }
        const key = `img_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
        await localDb.saveNotesImage(userId.value, key, fileOrBlob);
        const safeAlt = String(altLabel || "diagram").replace(/[\[\]\r\n]/g, "").trim() || "diagram";
        insertSnippet(`\n![${safeAlt}](img:${key})\n`);
        await refreshStorageBytes();
      }

      function triggerImageUpload() {
        imageUploadInputRef.value?.click();
      }

      async function onImageFilePicked(ev) {
        const file = ev.target?.files?.[0];
        if (ev.target) ev.target.value = "";
        if (!file) return;
        const alt = file.name.replace(/\.[^.]+$/, "");
        await storeImageAndInsert(file, alt);
      }

      function onEditorDragEnter() {
        isDraggingFile.value = true;
      }

      function onEditorDragLeave(ev) {
        if (ev.currentTarget && !ev.currentTarget.contains(ev.relatedTarget)) {
          isDraggingFile.value = false;
        }
      }

      async function onEditorDrop(ev) {
        isDraggingFile.value = false;
        const file = ev.dataTransfer?.files?.[0];
        if (!file) return;
        if (/^image\//i.test(file.type)) {
          await storeImageAndInsert(file, file.name.replace(/\.[^.]+$/, ""));
          return;
        }
        if (/\.(md|markdown|txt)$/i.test(file.name) || file.type === "text/plain") {
          const text = await file.text();
          await handleMarkdownTextLoad(text, file.name);
        } else {
          store.toast("Drop a .md/.markdown/.txt file or an image.", "warning");
        }
      }

      async function onEditorPaste(ev) {
        const items = Array.from(ev.clipboardData?.items || []);
        const imgItem = items.find((it) => it.kind === "file" && /^image\//i.test(it.type || ""));
        if (imgItem) {
          ev.preventDefault();
          const blob = imgItem.getAsFile();
          if (blob) await storeImageAndInsert(blob, "pasted-image");
          return;
        }
        const text = ev.clipboardData?.getData("text/plain");
        if (text && (/<style[\s>]/i.test(text) || /@page\s*\{/i.test(text))) {
          ev.preventDefault();
          const stripped = NP.stripStyleAndAtPage(text);
          insertSnippet(stripped);
          store.toast("Stripped <style> and @page rules from pasted text.", "info");
        }
      }

      /* Textarea Editing & Shortcut Helpers */
      function insertSnippet(snippet) {
        const el = editorRef.value;
        if (!el) {
          rawMarkdown.value += snippet;
          onMarkdownInput();
          return;
        }
        const start = el.selectionStart || 0;
        const end = el.selectionEnd || 0;
        const val = rawMarkdown.value || "";
        rawMarkdown.value = val.slice(0, start) + snippet + val.slice(end);
        onMarkdownInput();
        nextTick(() => {
          el.focus();
          const pos = start + snippet.length;
          el.setSelectionRange(pos, pos);
        });
      }

      function applyWrap(prefix, suffix, placeholder) {
        const el = editorRef.value;
        if (!el) return;
        const start = el.selectionStart || 0;
        const end = el.selectionEnd || 0;
        const val = rawMarkdown.value || "";
        const selected = val.slice(start, end) || placeholder;
        rawMarkdown.value = val.slice(0, start) + prefix + selected + suffix + val.slice(end);
        onMarkdownInput();
        nextTick(() => {
          el.focus();
          el.setSelectionRange(start + prefix.length, start + prefix.length + selected.length);
        });
      }

      function applyLink() {
        const el = editorRef.value;
        if (!el) return;
        const start = el.selectionStart || 0;
        const end = el.selectionEnd || 0;
        const val = rawMarkdown.value || "";
        const selected = val.slice(start, end) || "link text";
        const snippet = `[${selected}](https://)`;
        rawMarkdown.value = val.slice(0, start) + snippet + val.slice(end);
        onMarkdownInput();
        nextTick(() => {
          el.focus();
          const urlStart = start + selected.length + 3;
          el.setSelectionRange(urlStart, urlStart + 8);
        });
      }

      function insertLinePrefix(prefix) {
        const el = editorRef.value;
        if (!el) return;
        const start = el.selectionStart || 0;
        const val = rawMarkdown.value || "";
        const lineStart = val.lastIndexOf("\n", start - 1) + 1;
        rawMarkdown.value = val.slice(0, lineStart) + prefix + val.slice(lineStart);
        onMarkdownInput();
        nextTick(() => {
          el.focus();
          const pos = start + prefix.length;
          el.setSelectionRange(pos, pos);
        });
      }

      function onEditorKeydown(ev) {
        if (ev.key === "Tab") {
          ev.preventDefault();
          const el = editorRef.value;
          const start = el.selectionStart || 0;
          const end = el.selectionEnd || 0;
          const val = rawMarkdown.value || "";
          if (ev.shiftKey) {
            const lineStart = val.lastIndexOf("\n", start - 1) + 1;
            if (val.slice(lineStart, lineStart + 2) === "  ") {
              rawMarkdown.value = val.slice(0, lineStart) + val.slice(lineStart + 2);
              onMarkdownInput();
              nextTick(() => el.setSelectionRange(Math.max(lineStart, start - 2), Math.max(lineStart, end - 2)));
            }
            return;
          }
          rawMarkdown.value = val.slice(0, start) + "  " + val.slice(end);
          onMarkdownInput();
          nextTick(() => el.setSelectionRange(start + 2, start + 2));
          return;
        }
        const mod = ev.ctrlKey || ev.metaKey;
        if (!mod) return;
        const k = String(ev.key || "").toLowerCase();
        if (k === "b") {
          ev.preventDefault();
          applyWrap("**", "**", "bold text");
        } else if (k === "i") {
          ev.preventDefault();
          applyWrap("*", "*", "italic text");
        } else if (k === "k") {
          ev.preventDefault();
          applyLink();
        } else if (k === "s") {
          ev.preventDefault();
          saveCurrentDraftNow().then(() => store.toast("Draft saved to device.", "success"));
        } else if (k === "p") {
          ev.preventDefault();
          exportPdf();
        }
      }

      function onEditorScroll() {
        if (!settings.scrollSync || !editorRef.value || !previewWrapperRef.value) return;
        if (syncingScrollSource === "preview") return;
        const ed = editorRef.value;
        const pw = previewWrapperRef.value;
        const maxEd = ed.scrollHeight - ed.clientHeight;
        const maxPw = pw.scrollHeight - pw.clientHeight;
        if (maxEd <= 0 || maxPw <= 0) return;
        syncingScrollSource = "editor";
        pw.scrollTop = (ed.scrollTop / maxEd) * maxPw;
        requestAnimationFrame(() => {
          syncingScrollSource = null;
        });
      }

      function onPreviewScroll() {
        if (!settings.scrollSync || !editorRef.value || !previewWrapperRef.value) return;
        if (syncingScrollSource === "editor") return;
        const ed = editorRef.value;
        const pw = previewWrapperRef.value;
        const maxEd = ed.scrollHeight - ed.clientHeight;
        const maxPw = pw.scrollHeight - pw.clientHeight;
        if (maxEd <= 0 || maxPw <= 0) return;
        syncingScrollSource = "preview";
        ed.scrollTop = (pw.scrollTop / maxPw) * maxEd;
        requestAnimationFrame(() => {
          syncingScrollSource = null;
        });
      }

      /* Print / Export PDF Engine */
      async function serializePreviewForPrint(options) {
        await renderNow(true);
        if (!paperRootRef.value) return "";
        const clone = paperRootRef.value.cloneNode(true);
        const imgs = Array.from(clone.querySelectorAll("img"));
        for (const img of imgs) {
          const imgKey = img.getAttribute("data-notes-img-key");
          if (imgKey && userId.value) {
            const dataUrl = await localDb.getNotesImageDataUrl(userId.value, imgKey);
            if (dataUrl) img.setAttribute("src", dataUrl);
          }
          img.removeAttribute("data-notes-img-key");
        }
        const tocItems = NP.buildTableOfContents(clone);
        const contentHtml = clone.innerHTML;
        return NP.buildPrintHtmlDocument({
          title: docMeta.value.title,
          palette: settings.palette,
          density: settings.density,
          twoColumn: settings.twoColumn,
          printSettings: settings.printSettings,
          tocItems,
          contentHtml,
          origin: window.location.origin,
          includeInteractiveToolbar: Boolean(options && options.includeInteractiveToolbar),
        });
      }

      async function waitForWindowAssetsReady(win) {
        try {
          if (win.document && win.document.fonts && win.document.fonts.ready) {
            await Promise.race([
              win.document.fonts.ready,
              new Promise((r) => setTimeout(r, 1500)),
            ]);
          }
        } catch (_) {}
        const imgs = Array.from(win.document?.querySelectorAll("img") || []);
        await Promise.all(
          imgs.map((img) => {
            if (img.complete) {
              return typeof img.decode === "function" ? img.decode().catch(() => {}) : Promise.resolve();
            }
            return new Promise((res) => {
              img.addEventListener("load", () => res(), { once: true });
              img.addEventListener("error", () => res(), { once: true });
              setTimeout(res, 1500);
            });
          })
        );
      }

      async function exportPdf() {
        try {
          await saveCurrentDraftNow();
          const htmlDoc = await serializePreviewForPrint({ includeInteractiveToolbar: false });
          if (!htmlDoc) return;

          const iframe = document.createElement("iframe");
          iframe.setAttribute("title", "PDF Print Frame");
          iframe.style.position = "fixed";
          iframe.style.width = "0";
          iframe.style.height = "0";
          iframe.style.border = "0";
          iframe.style.opacity = "0";
          iframe.style.pointerEvents = "none";

          const prevDocTitle = document.title;
          document.title = docMeta.value.title;

          const cleanup = () => {
            document.title = prevDocTitle;
            if (iframe.parentNode) iframe.remove();
          };

          iframe.addEventListener("load", async () => {
            const win = iframe.contentWindow;
            if (!win) {
              cleanup();
              return;
            }
            win.addEventListener("afterprint", cleanup, { once: true });
            await waitForWindowAssetsReady(win);
            try {
              win.focus();
              win.print();
            } finally {
              // Fallback cleanup if afterprint doesn't fire (some mobile/headless environments)
              setTimeout(cleanup, 60000);
            }
          });

          iframe.srcdoc = htmlDoc;
          document.body.appendChild(iframe);
        } catch (err) {
          store.toast(err.message || "Could not prepare print document.", "danger");
        }
      }

      async function openPrintInNewTab() {
        try {
          await saveCurrentDraftNow();
          const htmlDoc = await serializePreviewForPrint({ includeInteractiveToolbar: true });
          const blob = new Blob([htmlDoc], { type: "text/html;charset=utf-8" });
          const url = URL.createObjectURL(blob);
          const popup = window.open(url, "_blank", "noopener");
          if (!popup) {
            store.toast("Pop-up blocked. Allow pop-ups to open print view in a new tab.", "warning");
          }
          setTimeout(() => URL.revokeObjectURL(url), 60000);
        } catch (err) {
          store.toast(err.message || "Could not open print view.", "danger");
        }
      }

      async function openInListen() {
        await saveCurrentDraftNow();
        const content = rawMarkdown.value || "";
        const uid = userId.value;
        if (typeof sessionStorage !== "undefined") {
          sessionStorage.setItem("ef_listen_handoff", content);
        }
        if (uid && typeof localDb !== "undefined" && localDb.setPref) {
          await localDb.setPref(uid, "listen_handoff", { content, at: Date.now() }).catch(() => {});
        }
        window.location.hash = "#/listen?from=notes";
      }

      watch(userId, async (val) => {
        if (val) {
          await loadUserSettings();
          await loadUserDrafts();
        }
      });

      onMounted(async () => {
        if (userId.value) {
          await loadUserSettings();
          await loadUserDrafts();
        } else {
          renderNow(true);
        }
        window.addEventListener("beforeunload", saveCurrentDraftNow);
      });

      onBeforeUnmount(() => {
        if (autosaveTimer) clearTimeout(autosaveTimer);
        if (renderDebounceTimer) clearTimeout(renderDebounceTimer);
        window.removeEventListener("beforeunload", saveCurrentDraftNow);
        saveCurrentDraftNow();
      });

      return {
        store,
        editorRef,
        previewWrapperRef,
        paperRootRef,
        mdFileInputRef,
        draftsImportInputRef,
        imageUploadInputRef,
        drafts,
        currentDraftId,
        currentDraftName,
        rawMarkdown,
        settings,
        palettes,
        densities,
        cleanupDefs,
        stats,
        docMeta,
        storageLabel,
        isRendering,
        saveStatusLabel,
        remoteImagesBlocked,
        isDraggingFile,
        mobileTab,
        helpTipOpen,
        pageSetupOpen,
        cleanupPopoverOpen,
        backupMenuOpen,
        renameModalOpen,
        renameValue,
        deleteModalOpen,
        importChoiceModal,
        closeTransientPopovers,
        persistSettings,
        setLayout,
        onSelectDraft,
        createNewDraft,
        openRenameModal,
        confirmRename,
        duplicateCurrentDraft,
        confirmDeleteDraft,
        renderNow,
        onMarkdownInput,
        onCleanupOptionChange,
        resetCleanupOptions,
        switchToMobilePreview,
        triggerMdUpload,
        onMdFilePicked,
        downloadMarkdown,
        loadSample,
        exportAllDraftsJson,
        triggerImportDrafts,
        onImportDraftsPicked,
        resolveImportChoice,
        triggerImageUpload,
        onImageFilePicked,
        onEditorDragEnter,
        onEditorDragLeave,
        onEditorDrop,
        onEditorPaste,
        applyWrap,
        applyLink,
        insertLinePrefix,
        insertSnippet,
        onEditorKeydown,
        onEditorScroll,
        onPreviewScroll,
        exportPdf,
        openPrintInNewTab,
        openInListen,
      };
    },
  };
})();

window.NotesPdfView = NotesPdfView;
