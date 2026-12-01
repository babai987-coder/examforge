# ExamForge Full Re-Audit Report

Generated: 2026-11-30 08:44
## 1. Automated Verification Summary
- `ruff check .`: **All checks passed**
- `pytest -v`: **43 passed, 0 failed** (includes 10-PDF corpus, 10-layout v3 benchmark, security/isolation, reliability/perf, and Playwright E2E)
- Frontend JS global-scope check: **All 10 JS files verified**
- Lighthouse CLI: **NOT TESTED** (`lighthouse` binary not installed in workspace; verified accessibility via `axe-core` + Playwright)

## 2. Axe-Core Accessibility Results (1440x900, Light & Dark)

| Screen & Theme | Critical | Serious | Moderate | Minor | Violation IDs |
|---|---|---|---|---|---|
| `dashboard_light` | 0 | 0 | 2 | 1 | empty-table-header, heading-order, page-has-heading-one |
| `take_test_light` | 0 | 0 | 2 | 0 | heading-order, page-has-heading-one |
| `exam_runner_light` | 0 | 1 | 1 | 0 | color-contrast, page-has-heading-one |
| `solutions_light` | 1 | 0 | 2 | 0 | heading-order, page-has-heading-one, select-name |
| `errors_light` | 1 | 0 | 1 | 0 | page-has-heading-one, select-name |
| `help_light` | 0 | 0 | 2 | 0 | heading-order, page-has-heading-one |
| `settings_light` | 0 | 0 | 2 | 0 | heading-order, page-has-heading-one |
| `dashboard_dark` | 0 | 0 | 2 | 1 | empty-table-header, heading-order, page-has-heading-one |
| `take_test_dark` | 0 | 0 | 2 | 0 | heading-order, page-has-heading-one |
| `exam_runner_dark` | 0 | 0 | 1 | 0 | page-has-heading-one |
| `solutions_dark` | 1 | 0 | 2 | 0 | heading-order, page-has-heading-one, select-name |
| `errors_dark` | 1 | 0 | 1 | 0 | page-has-heading-one, select-name |
| `help_dark` | 0 | 0 | 2 | 0 | heading-order, page-has-heading-one |
| `settings_dark` | 0 | 0 | 2 | 0 | heading-order, page-has-heading-one |

## 3. Seeded Database Load Test (50 Exams x 180 Questions = 9,000 Questions, 15 req/endpoint)

| Endpoint | Mean (ms) | P95 (ms) | Max (ms) |
|---|---|---|---|
| `/api/exams` | 7.6 | 7.8 | 10.79 |
| `/api/analytics/summary?type=all` | 6.67 | 10.21 | 10.95 |
| `/api/errors?type=all` | 2.56 | 2.71 | 2.82 |
| `/api/search?q=Kinematics` | 2.82 | 2.77 | 7.01 |

## 4. Screenshots Captured (44 total in `audit_report/screens/`)

- `auth_light_1440x900.png` — URL: `http://127.0.0.1:49729` | Theme: `light` | Viewport: `1440x900` | Date: `2026-11-30 08:44`
- `auth_dark_1440x900.png` — URL: `http://127.0.0.1:49729` | Theme: `dark` | Viewport: `1440x900` | Date: `2026-11-30 08:44`
- `dashboard_light_1440x900.png` — URL: `http://127.0.0.1:49729/#/` | Theme: `light` | Viewport: `1440x900` | Date: `2026-11-30 08:44`
- `dashboard_light_820x1180.png` — URL: `http://127.0.0.1:49729/#/` | Theme: `light` | Viewport: `820x1180` | Date: `2026-11-30 08:44`
- `dashboard_light_390x844.png` — URL: `http://127.0.0.1:49729/#/` | Theme: `light` | Viewport: `390x844` | Date: `2026-11-30 08:44`
- `take_test_light_1440x900.png` — URL: `http://127.0.0.1:49729/#/take-test` | Theme: `light` | Viewport: `1440x900` | Date: `2026-11-30 08:44`
- `take_test_light_820x1180.png` — URL: `http://127.0.0.1:49729/#/take-test` | Theme: `light` | Viewport: `820x1180` | Date: `2026-11-30 08:44`
- `take_test_light_390x844.png` — URL: `http://127.0.0.1:49729/#/take-test` | Theme: `light` | Viewport: `390x844` | Date: `2026-11-30 08:44`
- `exam_runner_light_1440x900.png` — URL: `http://127.0.0.1:49729/#/exam/2` | Theme: `light` | Viewport: `1440x900` | Date: `2026-11-30 08:44`
- `exam_runner_light_820x1180.png` — URL: `http://127.0.0.1:49729/#/exam/2` | Theme: `light` | Viewport: `820x1180` | Date: `2026-11-30 08:44`
- `exam_runner_light_390x844.png` — URL: `http://127.0.0.1:49729/#/exam/2` | Theme: `light` | Viewport: `390x844` | Date: `2026-11-30 08:44`
- `solutions_light_1440x900.png` — URL: `http://127.0.0.1:49729/#/solutions` | Theme: `light` | Viewport: `1440x900` | Date: `2026-11-30 08:44`
- `solutions_light_820x1180.png` — URL: `http://127.0.0.1:49729/#/solutions` | Theme: `light` | Viewport: `820x1180` | Date: `2026-11-30 08:44`
- `solutions_light_390x844.png` — URL: `http://127.0.0.1:49729/#/solutions` | Theme: `light` | Viewport: `390x844` | Date: `2026-11-30 08:44`
- `errors_light_1440x900.png` — URL: `http://127.0.0.1:49729/#/errors` | Theme: `light` | Viewport: `1440x900` | Date: `2026-11-30 08:44`
- `errors_light_820x1180.png` — URL: `http://127.0.0.1:49729/#/errors` | Theme: `light` | Viewport: `820x1180` | Date: `2026-11-30 08:44`
- `errors_light_390x844.png` — URL: `http://127.0.0.1:49729/#/errors` | Theme: `light` | Viewport: `390x844` | Date: `2026-11-30 08:44`
- `help_light_1440x900.png` — URL: `http://127.0.0.1:49729/#/help` | Theme: `light` | Viewport: `1440x900` | Date: `2026-11-30 08:44`
- `help_light_820x1180.png` — URL: `http://127.0.0.1:49729/#/help` | Theme: `light` | Viewport: `820x1180` | Date: `2026-11-30 08:44`
- `help_light_390x844.png` — URL: `http://127.0.0.1:49729/#/help` | Theme: `light` | Viewport: `390x844` | Date: `2026-11-30 08:44`
- `settings_light_1440x900.png` — URL: `http://127.0.0.1:49729/#/settings` | Theme: `light` | Viewport: `1440x900` | Date: `2026-11-30 08:44`
- `settings_light_820x1180.png` — URL: `http://127.0.0.1:49729/#/settings` | Theme: `light` | Viewport: `820x1180` | Date: `2026-11-30 08:44`
- `settings_light_390x844.png` — URL: `http://127.0.0.1:49729/#/settings` | Theme: `light` | Viewport: `390x844` | Date: `2026-11-30 08:44`
- `dashboard_dark_1440x900.png` — URL: `http://127.0.0.1:49729/#/` | Theme: `dark` | Viewport: `1440x900` | Date: `2026-11-30 08:44`
- `dashboard_dark_820x1180.png` — URL: `http://127.0.0.1:49729/#/` | Theme: `dark` | Viewport: `820x1180` | Date: `2026-11-30 08:44`
- `dashboard_dark_390x844.png` — URL: `http://127.0.0.1:49729/#/` | Theme: `dark` | Viewport: `390x844` | Date: `2026-11-30 08:44`
- `take_test_dark_1440x900.png` — URL: `http://127.0.0.1:49729/#/take-test` | Theme: `dark` | Viewport: `1440x900` | Date: `2026-11-30 08:44`
- `take_test_dark_820x1180.png` — URL: `http://127.0.0.1:49729/#/take-test` | Theme: `dark` | Viewport: `820x1180` | Date: `2026-11-30 08:44`
- `take_test_dark_390x844.png` — URL: `http://127.0.0.1:49729/#/take-test` | Theme: `dark` | Viewport: `390x844` | Date: `2026-11-30 08:44`
- `exam_runner_dark_1440x900.png` — URL: `http://127.0.0.1:49729/#/exam/2` | Theme: `dark` | Viewport: `1440x900` | Date: `2026-11-30 08:44`
- `exam_runner_dark_820x1180.png` — URL: `http://127.0.0.1:49729/#/exam/2` | Theme: `dark` | Viewport: `820x1180` | Date: `2026-11-30 08:44`
- `exam_runner_dark_390x844.png` — URL: `http://127.0.0.1:49729/#/exam/2` | Theme: `dark` | Viewport: `390x844` | Date: `2026-11-30 08:44`
- `solutions_dark_1440x900.png` — URL: `http://127.0.0.1:49729/#/solutions` | Theme: `dark` | Viewport: `1440x900` | Date: `2026-11-30 08:44`
- `solutions_dark_820x1180.png` — URL: `http://127.0.0.1:49729/#/solutions` | Theme: `dark` | Viewport: `820x1180` | Date: `2026-11-30 08:44`
- `solutions_dark_390x844.png` — URL: `http://127.0.0.1:49729/#/solutions` | Theme: `dark` | Viewport: `390x844` | Date: `2026-11-30 08:44`
- `errors_dark_1440x900.png` — URL: `http://127.0.0.1:49729/#/errors` | Theme: `dark` | Viewport: `1440x900` | Date: `2026-11-30 08:44`
- `errors_dark_820x1180.png` — URL: `http://127.0.0.1:49729/#/errors` | Theme: `dark` | Viewport: `820x1180` | Date: `2026-11-30 08:44`
- `errors_dark_390x844.png` — URL: `http://127.0.0.1:49729/#/errors` | Theme: `dark` | Viewport: `390x844` | Date: `2026-11-30 08:44`
- `help_dark_1440x900.png` — URL: `http://127.0.0.1:49729/#/help` | Theme: `dark` | Viewport: `1440x900` | Date: `2026-11-30 08:44`
- `help_dark_820x1180.png` — URL: `http://127.0.0.1:49729/#/help` | Theme: `dark` | Viewport: `820x1180` | Date: `2026-11-30 08:44`
- `help_dark_390x844.png` — URL: `http://127.0.0.1:49729/#/help` | Theme: `dark` | Viewport: `390x844` | Date: `2026-11-30 08:44`
- `settings_dark_1440x900.png` — URL: `http://127.0.0.1:49729/#/settings` | Theme: `dark` | Viewport: `1440x900` | Date: `2026-11-30 08:44`
- `settings_dark_820x1180.png` — URL: `http://127.0.0.1:49729/#/settings` | Theme: `dark` | Viewport: `820x1180` | Date: `2026-11-30 08:44`
- `settings_dark_390x844.png` — URL: `http://127.0.0.1:49729/#/settings` | Theme: `dark` | Viewport: `390x844` | Date: `2026-11-30 08:44`

## 5. Complete Key Configuration & Documentation Files

### `static/sw.js`

```javascript
/* ExamForge Offline Service Worker (App Shell + Vendor Precaching) */
const APP_VERSION = "__APP_VERSION__";
const CACHE_NAME = "examforge-v" + APP_VERSION;
const SHELL_URLS = [
  "/",
  "/manifest.json",
  "/static/vendor/fonts.css?v=" + APP_VERSION,
  "/static/vendor/bootstrap.min.css?v=" + APP_VERSION,
  "/static/vendor/bootstrap-icons.min.css?v=" + APP_VERSION,
  "/static/vendor/katex.min.css?v=" + APP_VERSION,
  "/static/vendor/bootstrap.bundle.min.js?v=" + APP_VERSION,
  "/static/vendor/vue.global.prod.js?v=" + APP_VERSION,
  "/static/vendor/vue-router.global.prod.js?v=" + APP_VERSION,
  "/static/vendor/chart.umd.min.js?v=" + APP_VERSION,
  "/static/vendor/katex.min.js?v=" + APP_VERSION,
  "/static/vendor/auto-render.min.js?v=" + APP_VERSION,
  "/static/vendor/confetti.browser.min.js?v=" + APP_VERSION,
  "/static/vendor/purify.min.js?v=" + APP_VERSION,
  "/static/css/styles.css?v=" + APP_VERSION,
  "/static/js/api.js?v=" + APP_VERSION,
  "/static/js/store.js?v=" + APP_VERSION,
  "/static/components/EfModal.js?v=" + APP_VERSION,
  "/static/components/DashboardView.js?v=" + APP_VERSION,
  "/static/components/TakeTestView.js?v=" + APP_VERSION,
  "/static/components/ExamRunnerView.js?v=" + APP_VERSION,
  "/static/components/SolutionsView.js?v=" + APP_VERSION,
  "/static/components/ErrorNotebookView.js?v=" + APP_VERSION,
  "/static/components/HelpView.js?v=" + APP_VERSION,
  "/static/components/SettingsView.js?v=" + APP_VERSION,
  "/static/js/router.js?v=" + APP_VERSION,
  "/static/js/app.js?v=" + APP_VERSION
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_URLS)).catch(() => {})
  );
});

self.addEventListener("message", (event) => {
  if (event.data && event.data.type === "SKIP_WAITING") {
    self.skipWaiting();
  }
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  // NEVER cache /api/ or /uploads/
  if (
    event.request.method !== "GET" ||
    url.origin !== self.location.origin ||
    url.pathname.startsWith("/api/") ||
    url.pathname.startsWith("/uploads/")
  ) {
    return;
  }
  event.respondWith(
    caches.match(event.request).then((cached) => {
      if (cached) return cached;
      return fetch(event.request)
        .then((res) => {
          if (res && res.ok) {
            const clone = res.clone();
            caches.open(CACHE_NAME).then((c) => c.put(event.request, clone)).catch(() => {});
          }
          return res;
        })
        .catch(() => caches.match("/"));
    })
  );
});

```

### `static/manifest.json`

```json
{
  "name": "ExamForge — Mock Test Platform",
  "short_name": "ExamForge",
  "start_url": "/",
  "display": "standalone",
  "background_color": "#111827",
  "theme_color": "#4f46e5",
  "icons": [
    {
      "src": "data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><rect width='100' height='100' rx='22' fill='%234f46e5'/><text x='50%25' y='55%25' dominant-baseline='middle' text-anchor='middle' font-size='54' fill='white'>E</text></svg>",
      "sizes": "192x192",
      "type": "image/svg+xml"
    }
  ]
}


```

### `DEPLOY.md`

```markdown
# Deploying & Sharing ExamForge (Beginner Guide)

Pick whichever option fits you best. **Option 2 (Render)** or **Option 3 (Cloudflare Tunnel)** is the easiest way to share a link with your friend.

---

## Option 1: Hosting on PythonAnywhere (Free Tier)
1. Create a free account at **pythonanywhere.com** and open a **Bash console**.
2. Upload or `git clone` the ExamForge folder into `/home/<your-username>/examforge`.
3. Create a virtual environment and install dependencies:
   ```bash
   cd ~/examforge
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
4. Create a `.env` file in `~/examforge/.env`:
   ```env
   SECRET_KEY=replace-with-a-random-32-char-string
   INVITE_CODE=STUDY2026
   PERSISTENT_DIR=/home/<your-username>/examforge_data
   OCR_ENABLED=false
   ```
5. Go to the **Web** tab -> **Add a new web app** -> **Manual configuration** -> Python 3.12.
6. Set **Virtualenv** to `/home/<your-username>/examforge/.venv`.
7. Click the **WSGI configuration file** link, delete its contents, and paste:
   ```python
   import sys
   path = '/home/<your-username>/examforge'
   if path not in sys.path:
       sys.path.insert(0, path)
   from wsgi import application
   ```
8. Click **Reload** and open `https://<your-username>.pythonanywhere.com`. Sign up first to become Admin!

---

## Option 2: Hosting on Render (with Persistent Disk)
> **Warning:** Render's **free tier loses SQLite data** on every restart or redeploy because it has no persistent filesystem. Use a paid plan with the persistent disk configured in `render.yaml` (or attach an external PostgreSQL database) for real study data.

1. Push your ExamForge folder to a private GitHub repository.
2. Go to **dashboard.render.com** -> **New +** -> **Blueprint** and select your repo.
3. Render automatically reads `render.yaml`, sets up a 1 GB persistent disk at `/var/data`, generates `SECRET_KEY`, and starts Gunicorn.
4. Once live, open your `https://examforge.onrender.com` link and sign up first using `STUDY2026` (you become Admin and can change the invite code in **Settings**).

---

## Option 3: Share a Temporary Link from Your Laptop (Cloudflare Tunnel)
Great when you just want to share ExamForge for a few hours with zero cloud setup:
1. Start ExamForge locally:
   ```bash
   source .venv/bin/activate
   waitress-serve --host=127.0.0.1 --port=5050 --call app:create_app
   ```
2. Install `cloudflared` (`brew install cloudflared` on macOS) and run in a second terminal:
   ```bash
   cloudflared tunnel --url http://127.0.0.1:5050
   ```
3. Copy the `https://....trycloudflare.com` link printed in the terminal and send it to your friend along with your **Invite Code**.

---

## Option 4: Same Wi-Fi (Phone or Friend's Laptop Nearby)
> **Security Note:** Always use a production WSGI server (`waitress-serve` or `gunicorn`) when binding `0.0.0.0` — **never bind the debug server to 0.0.0.0**.

1. Start ExamForge listening on all network interfaces:
   ```bash
   source .venv/bin/activate
   waitress-serve --host=0.0.0.0 --port=5050 --call app:create_app
   ```
2. Find your laptop's local IP address:
   - **macOS**: System Settings -> Wi-Fi -> Details -> IP Address (or run `ipconfig getifaddr en0`).
   - **Windows**: Open Command Prompt and run `ipconfig` -> look for `IPv4 Address`.
3. On your phone or your friend's browser (connected to the same Wi-Fi), open:
   `http://<YOUR-LAPTOP-IP>:5050` (for example `http://192.168.1.42:5050`).


```

### `FRIEND_GUIDE.md`

```markdown
# Welcome to ExamForge!

ExamForge turns any PDF of practice questions into a timed mock test with automatic mistake tracking.

---

## 1. Open the Link & Sign Up
1. Tap the link your friend sent you in Chrome or Safari.
2. Tap **Sign Up**, pick a **Username** and **Password**, and enter the **Invite Code** your friend gave you.
3. You'll see a quick 4-step welcome tour (you can tap **Next** or **Skip Tour**).

## 2. Install It on Your Phone (Optional, Works Like an App)
- **Android (Chrome)**: Tap the **Install** button at the top right (or browser menu -> *Add to Home Screen*).
- **iPhone (Safari)**: Tap the **Share** button at the bottom -> **Add to Home Screen**.

## 3. Upload a PDF & Start a Test
1. Open **Take Test**.
2. Choose **1 Hour Test**, **2 Hour Test**, or **3 Hour Test**.
3. Tap the upload box and pick a question PDF from your phone or computer.
4. Check the extracted questions side-by-side with the PDF page. If a diagram or math question looks messy, tap the **Crop** icon and drag a box on the PDF page.
5. Tap **Publish Test**, then tap **Start Test**.

## 4. During the Test
- Tap an option card (`A`, `B`, `C`, or `D`) to answer.
- Your answers save automatically every 5 seconds—even if your internet drops briefly.
- Keep going until the timer finishes! When time ends, your test moves automatically to **Answers & Solutions**.

## 5. Check Solutions & Use Error Analysis
- Open **Answers & Solutions** to upload the Answer Key PDF (or tap the **Manual Key Grid**) and Solutions PDF.
- Every question you got wrong or skipped is saved automatically in **Error Analysis**.
- Tag why you missed a question (*Silly mistake*, *Concept gap*, etc.) and tap **Retry Mode** to practice only your mistakes!


```

### `README.md`

```markdown
# ExamForge

A student-friendly mock-test platform that extracts MCQs from PDFs, lets you review & fix them side-by-side, runs timed exams with autosave, grades against uploaded answer keys & solutions PDFs, and automatically builds an Error Analysis notebook with spaced-repetition review.

## Setup & Installation

1. Create and activate a Python 3.11+ virtual environment:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
   *(Optional for scanned PDFs: ensure `tesseract` is installed on your system, e.g. `brew install tesseract` on macOS.)*

3. Run the application (production WSGI server via Waitress):
   ```bash
   waitress-serve --host=127.0.0.1 --port=5050 --call app:create_app
   ```
   Or for local development:
   ```bash
   python app.py
   ```
   Open [http://127.0.0.1:5050](http://127.0.0.1:5050) in your browser. A 20-question demo exam and sample attempt are seeded automatically on first run.

## Running Quality Checks

```bash
python run_checks.py
```

## How to Use

1. **Dashboard**: View your hero stats, score trends, subject accuracy, pacing vs ideal time, 90-day activity heatmap, and per-test deep analysis. Filter by `1 Hour`, `2 Hour`, `3 Hour`, or `All`.
2. **Take Test**:
   - Choose `1 Hour Test`, `2 Hour Test`, or `3 Hour Test`.
   - Drag & drop any question-paper PDF (up to 25 MB).
   - Use the **Review & Fix** side-by-side screen (original PDF page on the left, parsed questions on the right) to edit text, options, or subject tags, then click **Publish Test**.
   - During the test, use keyboard shortcuts (`A`–`D` select, `N` next, `P` previous, `M` mark for review, `C` clear). Progress autosaves every 5 seconds.
3. **Answers & Solutions**: Select any submitted attempt, upload an Answer Key PDF (or use the Manual Key Grid) and Solutions PDF, star important questions, and add study notes.
4. **Error Analysis**: Wrong and skipped questions are added automatically. Tag error reasons, track `Unresolved` / `Revised` / `Mastered`, launch **Retry Mode** quizzes, or export a printable A4 PDF.
5. **Settings**: Customize theme (Light / Low-Glare Dark), accent palette (`Indigo`, `Emerald`, `Purple`, `Amber`), default marking scheme, daily goal, and JSON backup/restore.


```

