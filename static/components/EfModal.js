/* Reusable Accessible Modal Component for ExamForge */

const EfModal = {
  props: {
    open: { type: Boolean, default: false },
    title: { type: String, default: "Dialog" },
    maxWidth: { type: String, default: "480px" },
  },
  emits: ["close"],
  template: `
    <div
      v-if="open"
      class="ef-modal-backdrop"
      role="dialog"
      aria-modal="true"
      :aria-labelledby="titleId"
      @click.self="$emit('close')"
      @keydown="onKeydown"
      ref="backdropRef"
    >
      <div class="ef-modal-card shadow-lg" :style="{ maxWidth: maxWidth, width: '100%' }" tabindex="-1" ref="cardRef">
        <div class="d-flex justify-content-between align-items-center mb-3">
          <h2 :id="titleId" class="h5 mb-0">{{ title }}</h2>
          <button type="button" class="btn-close" aria-label="Close modal" @click="$emit('close')"></button>
        </div>
        <slot></slot>
      </div>
    </div>
  `,
  setup(props, { emit }) {
    const { ref, watch, nextTick, onUnmounted } = Vue;
    const backdropRef = ref(null);
    const cardRef = ref(null);
    const titleId = "ef-modal-title-" + Math.random().toString(36).slice(2, 8);
    let previousFocus = null;

    function getFocusable() {
      if (!cardRef.value || typeof cardRef.value.querySelectorAll !== "function") return [];
      return Array.from(
        cardRef.value.querySelectorAll(
          'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
        )
      );
    }

    function onKeydown(e) {
      if (e.key === "Escape") {
        e.preventDefault();
        emit("close");
        return;
      }
      if (e.key === "Tab") {
        const focusables = getFocusable();
        if (focusables.length === 0) {
          e.preventDefault();
          return;
        }
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    }

    function onWindowEscape(e) {
      if (props.open && e.key === "Escape") {
        e.preventDefault();
        emit("close");
      }
    }

    watch(
      () => props.open,
      async (isOpen) => {
        if (isOpen) {
          previousFocus = typeof document !== "undefined" ? document.activeElement : null;
          if (typeof window !== "undefined" && typeof window.addEventListener === "function") {
            window.addEventListener("keydown", onWindowEscape);
          }
          await nextTick();
          const focusables = getFocusable();
          if (focusables.length > 0 && typeof focusables[0].focus === "function") {
            focusables[0].focus();
          } else if (cardRef.value && typeof cardRef.value.focus === "function") {
            cardRef.value.focus();
          }
        } else {
          if (typeof window !== "undefined" && typeof window.removeEventListener === "function") {
            window.removeEventListener("keydown", onWindowEscape);
          }
          if (previousFocus && typeof previousFocus.focus === "function") {
            previousFocus.focus();
            previousFocus = null;
          }
        }
      }
    );

    onUnmounted(() => {
      if (typeof window !== "undefined" && typeof window.removeEventListener === "function") {
        window.removeEventListener("keydown", onWindowEscape);
      }
      if (previousFocus && typeof previousFocus.focus === "function") {
        previousFocus.focus();
      }
    });

    return { backdropRef, cardRef, titleId, onKeydown };
  },
};

