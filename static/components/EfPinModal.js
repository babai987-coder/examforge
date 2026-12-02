/* Accessible Admin PIN Unlock & Initial Setup Modal built on EfModal */

const EfPinModal = {
  template: `
    <ef-modal
      :open="store.adminPin.modalOpen"
      :title="store.adminPin.pinSet ? 'Unlock Admin Console' : 'Create admin PIN'"
      max-width="440px"
      @close="cancelModal"
    >
      <div class="d-flex flex-column gap-3">
        <p class="small text-muted mb-0">
          <template v-if="store.adminPin.pinSet">
            Enter your Admin PIN to access Admin actions (idle lock after 15 min, max 60 min).
          </template>
          <template v-else>
            Set a server-enforced Admin PIN to lock Admin endpoints. Choose 4–12 characters (6 or more digits recommended).
          </template>
        </p>

        <div
          v-if="liveMessage"
          id="efPinLiveMsg"
          class="alert py-2 small mb-0"
          :class="store.adminPin.lockedOutFor > 0 ? 'alert-danger' : 'alert-warning'"
          role="status"
          aria-live="polite"
        >
          <i class="bi me-1" :class="store.adminPin.lockedOutFor > 0 ? 'bi-exclamation-octagon-fill' : 'bi-exclamation-triangle-fill'" aria-hidden="true"></i>
          {{ liveMessage }}
        </div>

        <!-- UNLOCK EXISTING PIN FORM -->
        <form v-if="store.adminPin.pinSet" @submit.prevent="submitUnlock" class="d-flex flex-column gap-3">
          <div>
            <label for="efPinInput" class="form-label small fw-semibold">Admin PIN</label>
            <div class="input-group">
              <input
                id="efPinInput"
                ref="pinInputRef"
                :type="showPin ? 'text' : 'password'"
                inputmode="numeric"
                autocomplete="off"
                maxlength="12"
                class="form-control"
                v-model="pinVal"
                :disabled="submitting"
                required
                placeholder="4–12 chars (6+ digits recommended)"
              />
              <button
                type="button"
                id="efPinToggleVis"
                class="btn btn-outline-secondary"
                @click="showPin = !showPin"
                :aria-label="showPin ? 'Hide PIN' : 'Show PIN'"
                :aria-pressed="showPin"
              >
                <i class="bi" :class="showPin ? 'bi-eye-slash' : 'bi-eye'" aria-hidden="true"></i>
              </button>
            </div>
            <div class="form-text">Hint: 6 or more digits recommended.</div>
          </div>

          <div class="d-flex justify-content-end gap-2">
            <button type="button" id="efPinCancelBtn" class="btn btn-outline-secondary btn-sm" @click="cancelModal">Cancel</button>
            <button type="submit" id="efPinSubmitBtn" class="btn btn-ef-primary btn-sm" :disabled="submitting || store.adminPin.lockedOutFor > 0">
              {{ submitting ? 'Verifying...' : 'Unlock' }}
            </button>
          </div>
        </form>

        <!-- INITIAL PIN CREATION FORM (no PIN set yet) -->
        <form v-else @submit.prevent="submitCreate" class="d-flex flex-column gap-3">
          <div>
            <label for="efPinCreate1" class="form-label small fw-semibold">New Admin PIN</label>
            <div class="input-group">
              <input
                id="efPinCreate1"
                ref="pinInputRef"
                :type="showPin ? 'text' : 'password'"
                inputmode="numeric"
                autocomplete="off"
                maxlength="12"
                minlength="4"
                class="form-control"
                v-model="newPin"
                :disabled="submitting"
                required
                placeholder="4–12 chars (6+ digits recommended)"
              />
              <button
                type="button"
                id="efPinToggleVis"
                class="btn btn-outline-secondary"
                @click="showPin = !showPin"
                :aria-label="showPin ? 'Hide PIN' : 'Show PIN'"
                :aria-pressed="showPin"
              >
                <i class="bi" :class="showPin ? 'bi-eye-slash' : 'bi-eye'" aria-hidden="true"></i>
              </button>
            </div>
            <div class="form-text">Hint: 6 or more digits recommended.</div>
          </div>

          <div>
            <label for="efPinCreate2" class="form-label small fw-semibold">Confirm New PIN</label>
            <input
              id="efPinCreate2"
              :type="showPin ? 'text' : 'password'"
              inputmode="numeric"
              autocomplete="off"
              maxlength="12"
              minlength="4"
              class="form-control"
              v-model="confirmPin"
              :disabled="submitting"
              required
              placeholder="Re-enter PIN"
            />
          </div>

          <div>
            <label for="efPinAcctPw" class="form-label small fw-semibold">Current Account Password</label>
            <input
              id="efPinAcctPw"
              type="password"
              autocomplete="current-password"
              class="form-control"
              v-model="acctPassword"
              :disabled="submitting"
              required
              placeholder="Verify your admin login password"
            />
          </div>

          <div class="d-flex justify-content-end gap-2">
            <button type="button" id="efPinCancelBtn" class="btn btn-outline-secondary btn-sm" @click="cancelModal">Cancel</button>
            <button type="submit" id="efPinSubmitBtn" class="btn btn-ef-primary btn-sm" :disabled="submitting">
              {{ submitting ? 'Saving...' : 'Create admin PIN' }}
            </button>
          </div>
        </form>
      </div>
    </ef-modal>
  `,

  setup() {
    const { ref, computed, watch, nextTick } = Vue;
    const pinVal = ref("");
    const newPin = ref("");
    const confirmPin = ref("");
    const acctPassword = ref("");
    const showPin = ref(false);
    const submitting = ref(false);
    const localError = ref("");
    const pinInputRef = ref(null);

    function formatMmSs(sec) {
      const s = Math.max(0, Number(sec || 0));
      const m = String(Math.floor(s / 60)).padStart(2, "0");
      const r = String(s % 60).padStart(2, "0");
      return `${m}:${r}`;
    }

    const liveMessage = computed(() => {
      if (store.adminPin.lockedOutFor > 0) {
        return `Too many attempts. Try again in ${formatMmSs(store.adminPin.lockedOutFor)}.`;
      }
      return localError.value || store.adminPin.error || "";
    });

    watch(
      () => store.adminPin.modalOpen,
      async (isOpen) => {
        if (isOpen) {
          pinVal.value = "";
          newPin.value = "";
          confirmPin.value = "";
          acctPassword.value = "";
          showPin.value = false;
          localError.value = "";
          await nextTick();
          if (pinInputRef.value && typeof pinInputRef.value.focus === "function") {
            pinInputRef.value.focus();
          }
        }
      }
    );

    function cancelModal() {
      pinVal.value = "";
      newPin.value = "";
      confirmPin.value = "";
      acctPassword.value = "";
      localError.value = "";
      store.closeAdminPinModal(false);
    }

    async function submitUnlock() {
      localError.value = "";
      submitting.value = true;
      try {
        const res = await api.post("/api/admin/pin/unlock", { pin: pinVal.value });
        pinVal.value = "";
        store.applyAdminUnlockState(res);
        store.closeAdminPinModal(true);
      } catch (err) {
        pinVal.value = "";
        if (err.data && err.data.locked_out_for > 0) {
          store.setAdminLockoutCountdown(err.data.locked_out_for);
        }
        localError.value = err.message || "Incorrect PIN.";
      } finally {
        submitting.value = false;
      }
    }

    async function submitCreate() {
      localError.value = "";
      if (newPin.value !== confirmPin.value) {
        localError.value = "PIN entries do not match.";
        return;
      }
      submitting.value = true;
      try {
        const res = await api.post("/api/admin/pin/set", {
          new_pin: newPin.value,
          account_password: acctPassword.value,
        });
        newPin.value = "";
        confirmPin.value = "";
        acctPassword.value = "";
        store.applyAdminUnlockState(res);
        store.toast("Admin PIN created and unlocked.", "success");
        store.closeAdminPinModal(true);
      } catch (err) {
        acctPassword.value = "";
        localError.value = err.message || "Could not create admin PIN.";
      } finally {
        submitting.value = false;
      }
    }

    return {
      store,
      pinVal,
      newPin,
      confirmPin,
      acctPassword,
      showPin,
      submitting,
      liveMessage,
      pinInputRef,
      cancelModal,
      submitUnlock,
      submitCreate,
    };
  },
};

