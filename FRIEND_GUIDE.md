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
- Tap an option card (`A`–`J`, depending on the question) or type your answer in the **TITA / Fill-in-the-blank** box.
- Your answers save automatically every 5 seconds—even if your internet drops briefly (offline answers wait safely on your device and sync when back online).
- The **Submit** button unlocks automatically near the end of your test (usually the last 10 minutes) so you can't end an exam by mistake early.
- Keep going until the timer finishes! When time ends, your test moves automatically to **Answers & Solutions**.

## 5. Check Solutions, Error Analysis & Day Summaries
- Open **Answers & Solutions** to browse your tests by date (with calendar dots) and click any exam card to check Wrong, Starred, or Skipped questions, align an Answer Key, and star key problems.
- Open **Error Analysis** to see your mistake days chronologically, open a **Day Summary** for auto-extracted key rules/takeaways and your daily Markdown note, run a **2-Minute Review**, export takeaways to PDF, or launch **Retry Mode** to re-practice mistakes! (Skipped questions never clutter your takeaway rules.)
- **Search & Jump to Date**: Press `/` to search across questions, takeaways, and day notes—clicking a takeaway or note opens that day's summary directly. Press `G` then `D` (or click the top-bar calendar icon) to jump straight to any date.

## 6. Notes -> PDF Studio & Device Storage Backups
- Open **Notes -> PDF** from the sidebar (or **More -> Notes -> PDF** on phone) to turn Markdown notes into clean printable A4/Letter PDFs with formulas, tables, callout cards, and diagrams.
- On phone or tablet, tap **Export PDF** and choose **Save as PDF** in the print dialog (on iPhone: **Share -> Save to Files**).
- ExamForge keeps your exam images and Notes -> PDF drafts (up to 50 drafts per user) on your device in IndexedDB so the site stays fast and light.
- Export a backup ZIP from **Settings** and back up notes via **Drafts JSON -> Export all drafts** regularly—especially on iPhone Safari, where clearing browser site data or long inactivity can clear local browser storage.

## 7. Listen (Turn Notes Into Spoken Study Audio)
- Open **Listen** (`#/listen`) from **Grow -> Listen** (or **More -> Listen** on phone), or click the **Listen** button inside **Notes -> PDF** or **Day Summary**.
- **Study Voices & Sliders**: Switch between **Study Voice - Female** and **Study Voice - Male**, adjust pitch/speed/volume/pause length, use presets (`Calm study`, `Focus`, `Energetic`, `Fast revision`), or open **Pronunciation** to customize how acronyms/terms sound.
- **Why Voices Differ Across Phones & Computers**: Listen uses the text-to-speech voices already built into your browser and device OS. Android, iPhone, Windows, and Mac each ship different voice packs (and some browsers don't offer both a male and female voice locally, so ExamForge adjusts pitch gently and shows steps to install extra system voices).
- **Phone Screen Lock & Online-Voice Privacy**:
  - Keep **Offline voices only** toggled **ON** (default) so no note text leaves your device. Turning it **OFF** allows cloud/Online browser voices, which send spoken chunks to your browser's speech provider.
  - Because Listen runs on built-in browser voices with zero server storage, audio cannot be saved as a `.wav` file, and many mobile browsers pause speech if your phone screen locks.

## 8. My Arena (Private Daily Workspace)
- Open **My Arena** from the sidebar (or **More -> My Arena** on phone) to organize your study day, track subjects/topics, and stay consistent:
  - **Today**: Type tasks like `Revise Backprop #DeepLearning 45m !high`, start live focus timers, carry over unfinished tasks from yesterday, or work offline (syncs automatically when reconnected).
  - **Subjects & Week**: Import subjects straight from your tests, update topic mastery status, review your 7-day plan, and click any square in your 90-day focus heatmap.
  - **Manifest & Notes**: Switch cleanly between **Manifest** (measurable goals, daily affirmation hero + Manage drawer, Vision Board + Visualization Slideshow) and **Notes** (compact reflection journal with mood faces, 3-step energy, Error Notebook links, `<ef-rich>` preview, or export straight to **Notes -> PDF**).
  - **Progress**: Review your Progress Card, 10 colorblind-friendly charts (with Accessible Table toggle), smart insights, and export a printable Progress Report PDF.
- **Complete Privacy**: Everything inside **My Arena** is 100% private to your account — admins cannot view or export your Arena tasks, notes, goals, or study logs.

## 8. Privacy
- The administrator can see your username, when you last used the app, and the names and scores of your tests. Passwords, **takeaways, day notes, starred questions**, and your private **My Arena** workspace are strictly owner-only and never visible in the admin panel or admin exports.

## 9. Server Admin PIN (Site Owner Only)
- If you host your own ExamForge instance as Admin, protect the **Admin** console by running `cd ~/examforge && source .venv/bin/activate && FLASK_APP=wsgi:app flask set-admin-pin` on the server (or clearing a forgotten PIN via `flask clear-admin-pin`). Never share your Admin PIN or save it in `.env` or the repository.

