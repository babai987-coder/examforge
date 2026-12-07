/* IndexedDB Device Storage for ExamForge Assets, Attempt Mirrors, Outbox, Preferences, and Streaming ZIP Backups */

const localDb = (function () {
  const DB_NAME = "examforge_local_v1";
  const DB_VERSION = 4;
  let _dbPromise = null;
  const _blobUrlCache = new Map();

  function isAvailable() {
    return typeof indexedDB !== "undefined";
  }

  function openDb() {
    if (!isAvailable()) {
      return Promise.reject(new Error("IndexedDB is not available in this browser."));
    }
    if (_dbPromise) return _dbPromise;
    _dbPromise = new Promise((resolve, reject) => {
      const req = indexedDB.open(DB_NAME, DB_VERSION);
      req.onupgradeneeded = (ev) => {
        const db = ev.target.result;
        if (!db.objectStoreNames.contains("assets")) {
          const st = db.createObjectStore("assets", { keyPath: ["userId", "assetKey"] });
          st.createIndex("byUser", "userId", { unique: false });
          st.createIndex("byExam", ["userId", "examId"], { unique: false });
        }
        if (!db.objectStoreNames.contains("attempt_mirrors")) {
          const st = db.createObjectStore("attempt_mirrors", { keyPath: ["userId", "attemptId"] });
          st.createIndex("byUser", "userId", { unique: false });
        }
        if (!db.objectStoreNames.contains("outbox")) {
          const st = db.createObjectStore("outbox", { keyPath: ["userId", "attemptId"] });
          st.createIndex("byUser", "userId", { unique: false });
        }
        if (!db.objectStoreNames.contains("prefs")) {
          const st = db.createObjectStore("prefs", { keyPath: ["userId", "key"] });
          st.createIndex("byUser", "userId", { unique: false });
        }
        if (!db.objectStoreNames.contains("notes_drafts")) {
          const st = db.createObjectStore("notes_drafts", { keyPath: ["userId", "draftId"] });
          st.createIndex("byUser", "userId", { unique: false });
        }
        if (!db.objectStoreNames.contains("swr_cache")) {
          const st = db.createObjectStore("swr_cache", { keyPath: ["userId", "cacheKey"] });
          st.createIndex("byUser", "userId", { unique: false });
        }
        if (!db.objectStoreNames.contains("arena_outbox")) {
          const st = db.createObjectStore("arena_outbox", { keyPath: ["userId", "opId"] });
          st.createIndex("byUser", "userId", { unique: false });
        }
      };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => {
        _dbPromise = null;
        reject(req.error || new Error("Failed to open IndexedDB."));
      };
    });
    return _dbPromise;
  }

  async function _tx(storeName, mode, fn) {
    const db = await openDb();
    return new Promise((resolve, reject) => {
      let resultVal;
      const tx = db.transaction(storeName, mode);
      const store = tx.objectStore(storeName);
      tx.oncomplete = () => resolve(resultVal);
      tx.onabort = () => reject(tx.error || new Error("IndexedDB transaction aborted."));
      tx.onerror = (ev) => {
        const err = ev?.target?.error || tx.error || new Error("IndexedDB error.");
        if (err && (err.name === "QuotaExceededError" || String(err.message || "").includes("QuotaExceeded"))) {
          if (typeof window !== "undefined" && typeof CustomEvent === "function") {
            window.dispatchEvent(new CustomEvent("ef-quota-exceeded", { detail: err }));
          }
        }
        reject(err);
      };
      try {
        const req = fn(store, (v) => { resultVal = v; });
        if (req && typeof req.onsuccess !== "undefined") {
          req.onsuccess = () => { resultVal = req.result; };
        }
      } catch (err) {
        reject(err);
      }
    });
  }

  async function _getAllByUser(storeName, userId) {
    if (!isAvailable() || userId == null) return [];
    const db = await openDb();
    return new Promise((resolve, reject) => {
      const tx = db.transaction(storeName, "readonly");
      const idx = tx.objectStore(storeName).index("byUser");
      const req = idx.getAll(Number(userId));
      req.onsuccess = () => resolve(req.result || []);
      req.onerror = () => reject(req.error || new Error("Failed reading IndexedDB."));
    });
  }

  async function sha256Hex(arrayBuffer) {
    if (typeof crypto === "undefined" || !crypto.subtle) {
      return null;
    }
    const digest = await crypto.subtle.digest("SHA-256", arrayBuffer);
    const bytes = new Uint8Array(digest);
    return Array.from(bytes).map((b) => b.toString(16).padStart(2, "0")).join("");
  }

  function _notifyQuotaIfNeeded(err) {
    if (err && (err.name === "QuotaExceededError" || String(err.message || "").includes("QuotaExceeded"))) {
      if (typeof window !== "undefined" && typeof CustomEvent === "function") {
        window.dispatchEvent(new CustomEvent("ef-quota-exceeded", { detail: err }));
      }
    }
  }

  async function putLocalBlob({ userId, assetKey, blob, sha256, mimeType, examId, examTitle, questionId, kind, relPath }) {
    const uid = Number(userId);
    const rec = {
      userId: uid,
      assetKey: String(assetKey),
      examId: examId != null ? Number(examId) : null,
      examTitle: examTitle || "",
      questionId: questionId != null ? Number(questionId) : null,
      kind: kind || "diagram",
      mimeType: mimeType || blob.type || "image/webp",
      byteSize: blob.size || 0,
      sha256: sha256 || null,
      relPath: relPath || null,
      blob,
      createdAt: new Date().toISOString(),
    };
    try {
      await _tx("assets", "readwrite", (st) => st.put(rec));
    } catch (err) {
      _notifyQuotaIfNeeded(err);
      throw err;
    }
    const cacheKey = `${uid}:${assetKey}`;
    const prev = _blobUrlCache.get(cacheKey);
    if (prev && typeof URL !== "undefined" && URL.revokeObjectURL) {
      try { URL.revokeObjectURL(prev); } catch (_) {}
      _blobUrlCache.delete(cacheKey);
    }
    return rec;
  }

  async function downloadVerifyAndStore(item) {
    const res = await fetch(item.url, { credentials: "same-origin" });
    if (!res.ok) {
      throw new Error(`Failed downloading asset (${res.status})`);
    }
    const buf = await res.arrayBuffer();
    const actualSha = await sha256Hex(buf);
    if (item.sha256 && actualSha && actualSha !== item.sha256) {
      throw new Error(`SHA-256 verification failed for ${item.assetKey}`);
    }
    const mime = item.mimeType || item.mime_type || res.headers.get("Content-Type") || "image/webp";
    const blob = new Blob([buf], { type: mime });
    return await putLocalBlob({
      userId: item.userId,
      assetKey: item.assetKey || item.asset_key,
      blob,
      sha256: actualSha || item.sha256,
      mimeType: mime,
      examId: item.examId ?? item.exam_id ?? null,
      examTitle: item.examTitle ?? item.exam_title ?? "",
      questionId: item.questionId ?? item.question_id ?? null,
      kind: item.kind || "diagram",
      relPath: item.relPath ?? item.rel_path ?? null,
    });
  }

  async function getAssetRecord(userId, assetKey) {
    if (!isAvailable() || userId == null || !assetKey) return null;
    try {
      return await _tx("assets", "readonly", (st) => st.get([Number(userId), String(assetKey)]));
    } catch (_) {
      return null;
    }
  }

  async function getAssetBlobUrl(userId, assetKey) {
    if (!isAvailable() || userId == null || !assetKey) return null;
    const cacheKey = `${Number(userId)}:${assetKey}`;
    if (_blobUrlCache.has(cacheKey)) {
      return _blobUrlCache.get(cacheKey);
    }
    const rec = await getAssetRecord(userId, assetKey);
    if (!rec || !rec.blob) return null;
    if (typeof URL !== "undefined" && URL.createObjectURL) {
      const url = URL.createObjectURL(rec.blob);
      _blobUrlCache.set(cacheKey, url);
      return url;
    }
    return null;
  }

  async function listUserAssets(userId) {
    try {
      return await _getAllByUser("assets", userId);
    } catch (_) {
      return [];
    }
  }

  async function getExamStorageSummary(userId) {
    const items = await listUserAssets(userId);
    const byExam = new Map();
    let totalBytes = 0;
    for (const item of items) {
      const sz = Number(item.byteSize || item.blob?.size || 0);
      totalBytes += sz;
      const eid = item.examId != null ? String(item.examId) : "drafts";
      if (!byExam.has(eid)) {
        byExam.set(eid, {
          examId: item.examId,
          examTitle: item.examTitle || (item.examId ? `Test #${item.examId}` : "Unpublished Drafts"),
          count: 0,
          bytes: 0,
        });
      }
      const grp = byExam.get(eid);
      grp.count += 1;
      grp.bytes += sz;
    }
    return { totalBytes, totalCount: items.length, exams: Array.from(byExam.values()) };
  }

  async function deleteExamAssets(userId, examId) {
    const uid = Number(userId);
    const items = await listUserAssets(uid);
    const matching = items.filter((it) => String(it.examId) === String(examId));
    if (!matching.length) return 0;
    await _tx("assets", "readwrite", (st) => {
      for (const it of matching) {
        st.delete([uid, it.assetKey]);
        const ck = `${uid}:${it.assetKey}`;
        const prev = _blobUrlCache.get(ck);
        if (prev && typeof URL !== "undefined" && URL.revokeObjectURL) {
          try { URL.revokeObjectURL(prev); } catch (_) {}
          _blobUrlCache.delete(ck);
        }
      }
    });
    return matching.length;
  }

  async function clearUserData(userId) {
    if (!isAvailable() || userId == null) return;
    const uid = Number(userId);
    for (const storeName of ["assets", "attempt_mirrors", "outbox", "prefs", "notes_drafts", "swr_cache", "arena_outbox"]) {
      const rows = await _getAllByUser(storeName, uid);
      if (!rows.length) continue;
      await _tx(storeName, "readwrite", (st) => {
        for (const r of rows) {
          if (storeName === "assets") {
            st.delete([uid, r.assetKey]);
            const ck = `${uid}:${r.assetKey}`;
            const prev = _blobUrlCache.get(ck);
            if (prev && typeof URL !== "undefined" && URL.revokeObjectURL) {
              try { URL.revokeObjectURL(prev); } catch (_) {}
              _blobUrlCache.delete(ck);
            }
          } else if (storeName === "prefs") {
            st.delete([uid, r.key]);
          } else if (storeName === "notes_drafts") {
            st.delete([uid, r.draftId]);
          } else if (storeName === "swr_cache") {
            st.delete([uid, r.cacheKey]);
          } else if (storeName === "arena_outbox") {
            st.delete([uid, r.opId]);
          } else {
            st.delete([uid, r.attemptId]);
          }
        }
      });
    }
  }

  async function getSwrCache(userId, cacheKey, maxAgeMs = 300000) {
    if (!isAvailable() || userId == null || !cacheKey) return null;
    try {
      const rec = await _tx("swr_cache", "readonly", (st) => st.get([Number(userId), String(cacheKey)]));
      if (!rec) return null;
      if (maxAgeMs > 0 && Date.now() - Number(rec.savedAt || 0) > maxAgeMs) return null;
      return rec.data ?? null;
    } catch (_) {
      return null;
    }
  }

  async function setSwrCache(userId, cacheKey, data) {
    if (!isAvailable() || userId == null || !cacheKey) return;
    try {
      const safeData = JSON.parse(JSON.stringify(data));
      await _tx("swr_cache", "readwrite", (st) =>
        st.put({ userId: Number(userId), cacheKey: String(cacheKey), data: safeData, savedAt: Date.now() })
      );
    } catch (_) {}
  }

  async function clearSwrCache(userId) {
    if (!isAvailable() || userId == null) return;
    const uid = Number(userId);
    try {
      const rows = await _getAllByUser("swr_cache", uid);
      if (!rows.length) return;
      await _tx("swr_cache", "readwrite", (st) => {
        for (const r of rows) {
          st.delete([uid, r.cacheKey]);
        }
      });
    } catch (_) {}
  }

  async function enqueueArenaOp(userId, op) {
    if (!isAvailable() || userId == null || !op) return null;
    const opId = String(op.op_id || `${Date.now()}_${Math.random().toString(36).slice(2, 8)}`);
    const rec = {
      userId: Number(userId),
      opId,
      kind: op.kind,
      target_id: op.target_id || null,
      payload: op.payload || {},
      createdAt: Date.now(),
    };
    try {
      await _tx("arena_outbox", "readwrite", (st) => st.put(rec));
    } catch (_) {}
    return opId;
  }

  async function getArenaOutbox(userId) {
    if (!isAvailable() || userId == null) return [];
    try {
      const rows = await _getAllByUser("arena_outbox", Number(userId));
      return rows.sort((a, b) => (a.createdAt || 0) - (b.createdAt || 0));
    } catch (_) {
      return [];
    }
  }

  async function removeArenaOutbox(userId, opIds) {
    if (!isAvailable() || userId == null || !opIds?.length) return;
    const uid = Number(userId);
    try {
      await _tx("arena_outbox", "readwrite", (st) => {
        for (const oid of opIds) {
          st.delete([uid, String(oid)]);
        }
      });
    } catch (_) {}
  }

  async function flushArenaOutbox(userId) {
    const queued = await getArenaOutbox(userId);
    if (!queued.length) return { flushed: 0, remaining: 0 };
    try {
      const ops = queued.map((q) => ({
        op_id: q.opId,
        kind: q.kind,
        target_id: q.target_id || undefined,
        payload: q.payload || {},
      }));
      const res = await api.post("/api/arena/sync", { ops });
      const applied = Array.isArray(res?.applied) ? res.applied : [];
      if (applied.length) {
        await removeArenaOutbox(userId, applied);
      }
      return { flushed: applied.length, remaining: Math.max(0, queued.length - applied.length) };
    } catch (_) {
      return { flushed: 0, remaining: queued.length };
    }
  }

  async function getPref(userId, key) {
    if (!isAvailable() || userId == null) return null;
    try {
      const rec = await _tx("prefs", "readonly", (st) => st.get([Number(userId), String(key)]));
      return rec ? rec.value : null;
    } catch (_) {
      return null;
    }
  }

  async function setPref(userId, key, value) {
    if (!isAvailable() || userId == null) return;
    try {
      await _tx("prefs", "readwrite", (st) => st.put({ userId: Number(userId), key: String(key), value }));
    } catch (_) {}
  }

  async function saveAttemptMirror(userId, attemptId, data) {
    if (!isAvailable() || userId == null || !attemptId) return;
    try {
      await _tx("attempt_mirrors", "readwrite", (st) =>
        st.put({
          userId: Number(userId),
          attemptId: Number(attemptId),
          savedAt: data.savedAt || Date.now(),
          responses: data.responses || [],
        })
      );
    } catch (err) {
      _notifyQuotaIfNeeded(err);
    }
  }

  async function loadAttemptMirror(userId, attemptId) {
    if (!isAvailable() || userId == null || !attemptId) return null;
    try {
      return await _tx("attempt_mirrors", "readonly", (st) => st.get([Number(userId), Number(attemptId)]));
    } catch (_) {
      return null;
    }
  }

  async function deleteAttemptMirror(userId, attemptId) {
    if (!isAvailable() || userId == null || !attemptId) return;
    try {
      await _tx("attempt_mirrors", "readwrite", (st) => st.delete([Number(userId), Number(attemptId)]));
    } catch (_) {}
  }

  async function enqueueOutbox(userId, attemptId, payload) {
    if (!isAvailable() || userId == null || !attemptId) return;
    try {
      await _tx("outbox", "readwrite", (st) =>
        st.put({
          userId: Number(userId),
          attemptId: Number(attemptId),
          payload,
          updatedAt: Date.now(),
        })
      );
    } catch (err) {
      _notifyQuotaIfNeeded(err);
    }
  }

  async function getOutbox(userId) {
    try {
      return await _getAllByUser("outbox", userId);
    } catch (_) {
      return [];
    }
  }

  async function removeOutbox(userId, attemptId) {
    if (!isAvailable() || userId == null || !attemptId) return;
    try {
      await _tx("outbox", "readwrite", (st) => st.delete([Number(userId), Number(attemptId)]));
    } catch (_) {}
  }

  async function flushOutbox(userId, postFn) {
    const items = await getOutbox(userId);
    let synced = 0;
    for (const item of items) {
      try {
        await postFn(`/api/attempts/${item.attemptId}/autosave`, item.payload);
        await removeOutbox(userId, item.attemptId);
        synced += 1;
      } catch (_) {}
    }
    return synced;
  }

  async function getStorageEstimate() {
    const fallback = { usage: 0, quota: 0, pct: 0, supported: false, persisted: false };
    if (typeof navigator === "undefined" || !navigator.storage) return fallback;
    let usage = 0;
    let quota = 0;
    let persisted = false;
    try {
      if (navigator.storage.estimate) {
        const est = await navigator.storage.estimate();
        usage = Number(est?.usage || 0);
        quota = Number(est?.quota || 0);
      }
      if (navigator.storage.persisted) {
        persisted = Boolean(await navigator.storage.persisted());
      }
    } catch (_) {}
    const pct = quota > 0 ? Math.min(100, Math.round((usage / quota) * 100)) : 0;
    return { usage, quota, pct, supported: Boolean(navigator.storage.estimate), persisted };
  }

  async function requestPersistence() {
    if (typeof navigator === "undefined" || !navigator.storage || !navigator.storage.persist) {
      return false;
    }
    try {
      return Boolean(await navigator.storage.persist());
    } catch (_) {
      return false;
    }
  }

  // Minimal CRC32 + Streaming-friendly Stored ZIP Builder & Parser (zero external deps)
  const _crcTable = (function () {
    const t = new Uint32Array(256);
    for (let i = 0; i < 256; i++) {
      let c = i;
      for (let j = 0; j < 8; j++) {
        c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1);
      }
      t[i] = c >>> 0;
    }
    return t;
  })();

  function _crc32(u8) {
    let crc = 0xffffffff;
    for (let i = 0; i < u8.length; i++) {
      crc = _crcTable[(crc ^ u8[i]) & 0xff] ^ (crc >>> 8);
    }
    return (crc ^ 0xffffffff) >>> 0;
  }

  function _dosTimeDate(d = new Date()) {
    const time = ((d.getHours() & 31) << 11) | ((d.getMinutes() & 63) << 5) | ((d.getSeconds() >> 1) & 31);
    const date = (((Math.max(1980, d.getFullYear()) - 1980) & 127) << 9) | (((d.getMonth() + 1) & 15) << 5) | (d.getDate() & 31);
    return { time, date };
  }

  async function buildBackupZipBlob(backupJsonObj, deviceAssets) {
    const enc = new TextEncoder();
    const parts = [];
    const central = [];
    let offset = 0;
    const dt = _dosTimeDate();
    const manifest = {
      format: "examforge-device-backup",
      version: 1,
      created_at: new Date().toISOString(),
      asset_count: (deviceAssets || []).length,
      assets: (deviceAssets || []).map((a) => ({
        asset_key: a.assetKey,
        exam_id: a.examId,
        exam_title: a.examTitle,
        question_id: a.questionId,
        kind: a.kind,
        sha256: a.sha256,
        mime_type: a.mimeType,
        rel_path: a.relPath,
        arcname: `images/${a.assetKey}.${(a.mimeType || "image/webp").split("/")[1] || "webp"}`,
      })),
    };

    const entries = [
      { name: "manifest.json", data: enc.encode(JSON.stringify(manifest, null, 2)) },
      { name: "backup.json", data: enc.encode(JSON.stringify(backupJsonObj, null, 2)) },
    ];
    for (let i = 0; i < (deviceAssets || []).length; i++) {
      const a = deviceAssets[i];
      if (!a.blob) continue;
      const buf = new Uint8Array(await a.blob.arrayBuffer());
      const ext = ((a.mimeType || "image/webp").split("/")[1] || "webp").replace("jpeg", "jpg");
      entries.push({ name: `images/${a.assetKey}.${ext}`, data: buf });
    }

    for (const ent of entries) {
      const nameBytes = enc.encode(ent.name);
      const data = ent.data;
      const crc = _crc32(data);
      const lh = new ArrayBuffer(30 + nameBytes.length);
      const lv = new DataView(lh);
      lv.setUint32(0, 0x04034b50, true);
      lv.setUint16(4, 20, true);
      lv.setUint16(6, 0x0800, true);
      lv.setUint16(8, 0, true);
      lv.setUint16(10, dt.time, true);
      lv.setUint16(12, dt.date, true);
      lv.setUint32(14, crc, true);
      lv.setUint32(18, data.length, true);
      lv.setUint32(22, data.length, true);
      lv.setUint16(26, nameBytes.length, true);
      lv.setUint16(28, 0, true);
      new Uint8Array(lh, 30).set(nameBytes);
      parts.push(new Uint8Array(lh), data);

      const ch = new ArrayBuffer(46 + nameBytes.length);
      const cv = new DataView(ch);
      cv.setUint32(0, 0x02014b50, true);
      cv.setUint16(4, 20, true);
      cv.setUint16(6, 20, true);
      cv.setUint16(8, 0x0800, true);
      cv.setUint16(10, 0, true);
      cv.setUint16(12, dt.time, true);
      cv.setUint16(14, dt.date, true);
      cv.setUint32(16, crc, true);
      cv.setUint32(20, data.length, true);
      cv.setUint32(24, data.length, true);
      cv.setUint16(28, nameBytes.length, true);
      cv.setUint16(30, 0, true);
      cv.setUint16(32, 0, true);
      cv.setUint16(34, 0, true);
      cv.setUint16(36, 0, true);
      cv.setUint32(38, 0, true);
      cv.setUint32(42, offset, true);
      new Uint8Array(ch, 46).set(nameBytes);
      central.push(new Uint8Array(ch));
      offset += 30 + nameBytes.length + data.length;
    }

    let cdSize = 0;
    for (const c of central) cdSize += c.length;
    const eocd = new ArrayBuffer(22);
    const ev = new DataView(eocd);
    ev.setUint32(0, 0x06054b50, true);
    ev.setUint16(4, 0, true);
    ev.setUint16(6, 0, true);
    ev.setUint16(8, entries.length, true);
    ev.setUint16(10, entries.length, true);
    ev.setUint32(12, cdSize, true);
    ev.setUint32(16, offset, true);
    ev.setUint16(20, 0, true);
    return new Blob([...parts, ...central, new Uint8Array(eocd)], { type: "application/zip" });
  }

  async function _inflateRaw(u8) {
    if (typeof DecompressionStream === "undefined") {
      throw new Error("This browser does not support compressed ZIP extraction.");
    }
    const ds = new DecompressionStream("deflate-raw");
    const stream = new Blob([u8]).stream().pipeThrough(ds);
    const ab = await new Response(stream).arrayBuffer();
    return new Uint8Array(ab);
  }

  async function parseBackupZipFile(fileOrBlob) {
    const ab = await fileOrBlob.arrayBuffer();
    const u8 = new Uint8Array(ab);
    const view = new DataView(ab);
    let eocdPos = -1;
    for (let i = u8.length - 22; i >= Math.max(0, u8.length - 65558); i--) {
      if (view.getUint32(i, true) === 0x06054b50) {
        eocdPos = i;
        break;
      }
    }
    if (eocdPos < 0) throw new Error("Invalid ZIP archive.");
    const entryCount = view.getUint16(eocdPos + 10, true);
    let cdPos = view.getUint32(eocdPos + 16, true);
    const dec = new TextDecoder();
    const files = new Map();
    for (let idx = 0; idx < entryCount; idx++) {
      if (view.getUint32(cdPos, true) !== 0x02014b50) break;
      const compMethod = view.getUint16(cdPos + 10, true);
      const compSize = view.getUint32(cdPos + 20, true);
      const nameLen = view.getUint16(cdPos + 28, true);
      const extraLen = view.getUint16(cdPos + 30, true);
      const cmtLen = view.getUint16(cdPos + 32, true);
      const lhOff = view.getUint32(cdPos + 42, true);
      const name = dec.decode(u8.subarray(cdPos + 46, cdPos + 46 + nameLen));
      cdPos += 46 + nameLen + extraLen + cmtLen;
      if (name.endsWith("/")) continue;
      const lhNameLen = view.getUint16(lhOff + 26, true);
      const lhExtraLen = view.getUint16(lhOff + 28, true);
      const dataStart = lhOff + 30 + lhNameLen + lhExtraLen;
      const rawSlice = u8.subarray(dataStart, dataStart + compSize);
      let payload;
      if (compMethod === 0) payload = rawSlice;
      else if (compMethod === 8) payload = await _inflateRaw(rawSlice);
      else throw new Error(`Unsupported ZIP compression method (${compMethod})`);
      files.set(name, payload);
    }
    return files;
  }

  const NOTES_MAX_DRAFTS = 50;

  function _lsDraftsKey(userId) {
    return `ef_notes_drafts_u_${Number(userId)}`;
  }

  function _lsPrefKey(userId, key) {
    return `ef_notes_pref_u_${Number(userId)}_${String(key)}`;
  }

  function _readLsDrafts(userId) {
    try {
      if (typeof localStorage === "undefined") return [];
      const raw = localStorage.getItem(_lsDraftsKey(userId));
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed : [];
    } catch (_) {
      return [];
    }
  }

  function _writeLsDrafts(userId, drafts) {
    try {
      if (typeof localStorage === "undefined") return;
      localStorage.setItem(_lsDraftsKey(userId), JSON.stringify(drafts || []));
    } catch (_) {}
  }

  async function listNotesDrafts(userId) {
    if (userId == null) return [];
    const uid = Number(userId);
    let rows = [];
    if (isAvailable()) {
      try {
        rows = await _getAllByUser("notes_drafts", uid);
      } catch (_) {
        rows = _readLsDrafts(uid);
      }
    } else {
      rows = _readLsDrafts(uid);
    }
    return rows.slice().sort((a, b) => Number(b.updatedAt || 0) - Number(a.updatedAt || 0));
  }

  async function saveNotesDraft(userId, draft) {
    if (userId == null || !draft || !draft.draftId) {
      throw new Error("Invalid notes draft.");
    }
    const uid = Number(userId);
    const existing = await listNotesDrafts(uid);
    const hasId = existing.some((d) => String(d.draftId) === String(draft.draftId));
    if (!hasId && existing.length >= NOTES_MAX_DRAFTS) {
      throw new Error(`Maximum of ${NOTES_MAX_DRAFTS} drafts reached. Delete an existing draft first.`);
    }
    const now = Date.now();
    const record = {
      userId: uid,
      draftId: String(draft.draftId),
      name: String(draft.name || "Untitled Notes").slice(0, 140),
      content: String(draft.content || ""),
      createdAt: Number(draft.createdAt || now),
      updatedAt: Number(draft.updatedAt || now),
    };
    if (isAvailable()) {
      try {
        await _tx("notes_drafts", "readwrite", (st) => st.put(record));
        return record;
      } catch (err) {
        _notifyQuotaIfNeeded(err);
      }
    }
    const updated = existing.filter((d) => String(d.draftId) !== record.draftId);
    updated.unshift(record);
    _writeLsDrafts(uid, updated);
    return record;
  }

  async function deleteNotesDraft(userId, draftId) {
    if (userId == null || !draftId) return;
    const uid = Number(userId);
    const idStr = String(draftId);
    if (isAvailable()) {
      try {
        await _tx("notes_drafts", "readwrite", (st) => st.delete([uid, idStr]));
      } catch (_) {}
    }
    const ls = _readLsDrafts(uid).filter((d) => String(d.draftId) !== idStr);
    _writeLsDrafts(uid, ls);
  }

  async function getNotesPref(userId, key) {
    if (userId == null) return null;
    const uid = Number(userId);
    if (isAvailable()) {
      try {
        const val = await getPref(uid, `notes_${String(key)}`);
        if (val !== null && val !== undefined) return val;
      } catch (_) {}
    }
    try {
      if (typeof localStorage === "undefined") return null;
      const raw = localStorage.getItem(_lsPrefKey(uid, key));
      return raw ? JSON.parse(raw) : null;
    } catch (_) {
      return null;
    }
  }

  async function setNotesPref(userId, key, value) {
    if (userId == null) return;
    const uid = Number(userId);
    if (isAvailable()) {
      await setPref(uid, `notes_${String(key)}`, value);
    }
    try {
      if (typeof localStorage !== "undefined") {
        localStorage.setItem(_lsPrefKey(uid, key), JSON.stringify(value));
      }
    } catch (_) {}
  }

  async function exportAllNotesDrafts(userId) {
    const drafts = await listNotesDrafts(userId);
    return {
      format: "examforge_notes_drafts_v1",
      exportedAt: new Date().toISOString(),
      drafts: drafts.map((d) => ({
        draftId: d.draftId,
        name: d.name,
        content: d.content,
        createdAt: d.createdAt,
        updatedAt: d.updatedAt,
      })),
    };
  }

  async function importNotesDrafts(userId, payload) {
    if (userId == null) return { imported: 0, skipped: 0 };
    const uid = Number(userId);
    const incoming = Array.isArray(payload) ? payload : (Array.isArray(payload?.drafts) ? payload.drafts : []);
    let imported = 0;
    let skipped = 0;
    const existing = await listNotesDrafts(uid);
    let currentCount = existing.length;
    const existingIds = new Set(existing.map((d) => String(d.draftId)));

    for (const item of incoming) {
      if (!item || typeof item !== "object") {
        skipped += 1;
        continue;
      }
      const draftId = String(item.draftId || `imp_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`);
      const isNew = !existingIds.has(draftId);
      if (isNew && currentCount >= NOTES_MAX_DRAFTS) {
        skipped += 1;
        continue;
      }
      await saveNotesDraft(uid, {
        draftId,
        name: String(item.name || "Imported Note"),
        content: String(item.content || ""),
        createdAt: Number(item.createdAt || Date.now()),
        updatedAt: Number(item.updatedAt || Date.now()),
      });
      if (isNew) {
        existingIds.add(draftId);
        currentCount += 1;
      }
      imported += 1;
    }
    return { imported, skipped };
  }

  async function saveNotesImage(userId, imageKey, blob) {
    if (userId == null || !imageKey || !blob) return null;
    const assetKey = `notesimg:${String(imageKey)}`;
    const mime = blob.type || "image/png";
    if (!isAvailable()) {
      return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => {
          try {
            if (typeof localStorage !== "undefined") {
              localStorage.setItem(_lsPrefKey(userId, assetKey), String(reader.result || ""));
            }
            resolve(String(reader.result || ""));
          } catch (err) {
            reject(err);
          }
        };
        reader.onerror = () => reject(new Error("Failed to read image."));
        reader.readAsDataURL(blob);
      });
    }
    await putLocalBlob({
      userId: Number(userId),
      assetKey,
      blob,
      mimeType: mime,
      kind: "notes_image",
    });
    return getAssetBlobUrl(Number(userId), assetKey);
  }

  async function getNotesImageDataUrl(userId, imageKey) {
    if (userId == null || !imageKey) return "";
    const assetKey = `notesimg:${String(imageKey)}`;
    if (isAvailable()) {
      const rec = await getAssetRecord(Number(userId), assetKey);
      if (rec && rec.blob) {
        return new Promise((resolve) => {
          const reader = new FileReader();
          reader.onload = () => resolve(String(reader.result || ""));
          reader.onerror = () => resolve("");
          reader.readAsDataURL(rec.blob);
        });
      }
    }
    try {
      if (typeof localStorage !== "undefined") {
        return localStorage.getItem(_lsPrefKey(userId, assetKey)) || "";
      }
    } catch (_) {}
    return "";
  }

  async function getNotesImageUrl(userId, imageKey) {
    if (userId == null || !imageKey) return "";
    const assetKey = `notesimg:${String(imageKey)}`;
    if (isAvailable()) {
      const url = await getAssetBlobUrl(Number(userId), assetKey);
      if (url) return url;
    }
    return getNotesImageDataUrl(userId, imageKey);
  }

  async function getNotesStorageBytes(userId) {
    if (userId == null) return 0;
    const uid = Number(userId);
    const enc = typeof TextEncoder !== "undefined" ? new TextEncoder() : null;
    const drafts = await listNotesDrafts(uid);
    let total = 0;
    for (const d of drafts) {
      const str = `${d.name || ""}${d.content || ""}`;
      total += enc ? enc.encode(str).length : str.length;
    }
    if (isAvailable()) {
      const assets = await listUserAssets(uid);
      for (const a of assets) {
        if (String(a.assetKey || "").startsWith("notesimg:")) {
          total += Number(a.byteSize || a.blob?.size || 0);
        }
      }
    }
    return total;
  }

  return {
    isAvailable,
    openDb,
    sha256Hex,
    putLocalBlob,
    downloadVerifyAndStore,
    getAssetRecord,
    getAssetBlobUrl,
    listUserAssets,
    getExamStorageSummary,
    deleteExamAssets,
    clearUserData,
    getSwrCache,
    setSwrCache,
    clearSwrCache,
    enqueueArenaOp,
    getArenaOutbox,
    removeArenaOutbox,
    flushArenaOutbox,
    getPref,
    setPref,
    listNotesDrafts,
    saveNotesDraft,
    deleteNotesDraft,
    getNotesPref,
    setNotesPref,
    exportAllNotesDrafts,
    importNotesDrafts,
    saveNotesImage,
    getNotesImageUrl,
    getNotesImageDataUrl,
    getNotesStorageBytes,
    saveAttemptMirror,
    loadAttemptMirror,
    deleteAttemptMirror,
    enqueueOutbox,
    getOutbox,
    removeOutbox,
    flushOutbox,
    getStorageEstimate,
    requestPersistence,
    buildBackupZipBlob,
    parseBackupZipFile,
  };
})();

