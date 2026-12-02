/* Reusable Asset Renderer (<ef-asset>) with IndexedDB Device Storage, Server Fallback & Missing-Image Restore */

const EfAsset = {
  props: {
    assetKey: { type: String, default: "" },
    src: { type: String, default: "" },
    sha256: { type: String, default: "" },
    storage: { type: String, default: "server" },
    examId: { type: [Number, String], default: null },
    examTitle: { type: String, default: "" },
    questionId: { type: [Number, String], default: null },
    alt: { type: String, default: "Question asset" },
    imgClass: { type: String, default: "img-fluid rounded border" },
    imgStyle: { type: String, default: "max-height: 280px;" },
  },

  template: `
    <div class="ef-asset-wrap">
      <img
        v-if="state === 'ready' && resolvedSrc"
        :src="resolvedSrc"
        :class="imgClass"
        :style="imgStyle"
        :alt="alt"
        @error="onImgError"
      />
      <div v-else-if="state === 'loading'" class="text-muted small py-2">
        <span class="spinner-border spinner-border-sm me-1" role="status" aria-hidden="true"></span>Loading image...
      </div>
      <div v-else-if="state === 'missing'" class="ef-asset-missing p-3 border rounded text-center bg-body-tertiary">
        <i class="bi bi-image fs-3 text-muted d-block mb-1" aria-hidden="true"></i>
        <div class="small fw-semibold mb-1">Missing on this device</div>
        <p class="small text-muted mb-2">
          This image is stored in another browser or was cleared from local device storage. Restore it from your image file or ZIP backup.
        </p>
        <label class="btn btn-ef-primary btn-sm mb-0">
          <i class="bi bi-upload me-1" aria-hidden="true"></i>Restore missing image
          <input
            type="file"
            accept="image/*,.zip,application/zip"
            class="d-none"
            :aria-label="'Restore missing image for ' + alt"
            @change="onRestoreFile"
          />
        </label>
      </div>
    </div>
  `,

  setup(props) {
    const { ref, watch, onMounted } = Vue;
    const state = ref("loading");
    const resolvedSrc = ref("");

    async function resolveAsset() {
      state.value = "loading";
      resolvedSrc.value = "";
      const uid = typeof store !== "undefined" ? store.user?.id : null;
      if (uid != null && props.assetKey && typeof localDb !== "undefined") {
        try {
          const blobUrl = await localDb.getAssetBlobUrl(uid, props.assetKey);
          if (blobUrl) {
            resolvedSrc.value = blobUrl;
            state.value = "ready";
            return;
          }
        } catch (_) {}
      }
      if (props.storage !== "device" && props.src) {
        resolvedSrc.value = props.src;
        state.value = "ready";
        return;
      }
      // If device-stored but missing from IndexedDB, still fall back to server src if explicitly provided unless it errors
      if (props.src && props.storage !== "device") {
        resolvedSrc.value = props.src;
        state.value = "ready";
        return;
      }
      state.value = "missing";
    }

    function onImgError() {
      state.value = "missing";
      resolvedSrc.value = "";
    }

    async function onRestoreFile(e) {
      const file = e.target.files?.[0];
      if (!file) return;
      const uid = typeof store !== "undefined" ? store.user?.id : null;
      if (uid == null || typeof localDb === "undefined") return;

      try {
        if (file.name.toLowerCase().endsWith(".zip")) {
          const files = await localDb.parseBackupZipFile(file);
          let restoredCount = 0;
          let matchedThis = false;
          const manifestBytes = files.get("manifest.json");
          const manifest = manifestBytes ? JSON.parse(new TextDecoder().decode(manifestBytes)) : null;
          if (manifest && Array.isArray(manifest.assets)) {
            for (const ent of manifest.assets) {
              const payload = files.get(ent.arcname);
              if (!payload) continue;
              const blob = new Blob([payload], { type: ent.mime_type || "image/webp" });
              await localDb.putLocalBlob({
                userId: uid,
                assetKey: ent.asset_key,
                blob,
                sha256: ent.sha256 || null,
                mimeType: ent.mime_type || "image/webp",
                examId: ent.exam_id,
                examTitle: ent.exam_title,
                questionId: ent.question_id,
                kind: ent.kind || "diagram",
                relPath: ent.rel_path,
              });
              restoredCount += 1;
              if (ent.asset_key === props.assetKey) matchedThis = true;
            }
          }
          if (!matchedThis) {
            for (const [name, payload] of files.entries()) {
              if (!name.startsWith("images/")) continue;
              const stem = name.slice("images/".length).split(".")[0];
              if (stem === props.assetKey) {
                const blob = new Blob([payload], { type: "image/webp" });
                await localDb.putLocalBlob({
                  userId: uid,
                  assetKey: props.assetKey,
                  blob,
                  sha256: props.sha256 || null,
                  mimeType: "image/webp",
                  examId: props.examId,
                  examTitle: props.examTitle,
                  questionId: props.questionId,
                });
                matchedThis = true;
                restoredCount += 1;
              }
            }
          }
          if (matchedThis) {
            store.toast(`Restored image${restoredCount > 1 ? "s" : ""} from backup!`, "success");
            await resolveAsset();
          } else {
            store.toast("That ZIP backup did not contain this image key.", "error");
          }
        } else {
          const buf = await file.arrayBuffer();
          const sha = await localDb.sha256Hex(buf);
          if (props.sha256 && sha && sha !== props.sha256) {
            store.toast("Selected image does not match expected SHA-256 checksum.", "error");
            e.target.value = "";
            return;
          }
          const keyToUse = props.assetKey || sha || `manual_${Date.now()}`;
          await localDb.putLocalBlob({
            userId: uid,
            assetKey: keyToUse,
            blob: file,
            sha256: sha,
            mimeType: file.type || "image/webp",
            examId: props.examId,
            examTitle: props.examTitle,
            questionId: props.questionId,
          });
          store.toast("Image restored to device storage!", "success");
          await resolveAsset();
        }
      } catch (err) {
        store.toast(err.message || "Could not restore image.", "error");
      }
      e.target.value = "";
    }

    onMounted(resolveAsset);
    watch(() => [props.assetKey, props.src, props.storage], resolveAsset);

    return { state, resolvedSrc, onImgError, onRestoreFile };
  },
};

