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
   PARSE_EXECUTOR=thread
   MAX_TOTAL_STORAGE_MB=450
   BACKUP_RETENTION_DAYS=7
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

## Environment Variables Reference

| Variable | Default | Description |
|---|---|---|
| `SECRET_KEY` | *(required)* | Strong random secret key for session signing |
| `INVITE_CODE` | *(auto-generated)* | Invite code required for registration |
| `ADMIN_USERNAME` | `admin` | Username automatically promoted to Admin on registration |
| `PERSISTENT_DIR` | `instance` | Persistent data directory for SQLite, uploads, and backups |
| `DATABASE_URL` | *(empty = SQLite)* | Optional SQLAlchemy DB URI |
| `SQLITE_JOURNAL_MODE` | `WAL` | SQLite journal mode (`WAL` default; `DELETE` on PythonAnywhere NFS) |
| `UPLOAD_DIR` | `instance/uploads` | Upload directory override |
| `MAX_UPLOAD_MB` | `25` | Single-upload size cap (MB) |
| `STORAGE_QUOTA_MB` | `200` | Per-user storage quota in MB |
| `MAX_TOTAL_STORAGE_MB` | `450` | Global upload storage cap across all users; warns at 80% |
| `BACKUP_RETENTION_DAYS` | `7` | Number of days to retain automated daily SQLite backups |
| `PARSE_EXECUTOR` | `process` | PDF parse mode: `process`, `thread`, or `inline` |
| `MAX_PDF_PAGES` | `200` | Page count limit (also caps `inline` upload parsing) |
| `OCR_ENABLED` | `true` | Enable/disable Tesseract OCR fallback |
| `MARKDOWN_IMPORT` | `0` | Enable optional `"Paste Markdown"` importer (`1` to enable; hidden by default) |
| `SESSION_COOKIE_SECURE` | `false` | Require HTTPS for session cookies (`true` on PythonAnywhere) |
| `FLASK_DEBUG` | `false` | Must remain `false` in production |
| `HOST` | `127.0.0.1` | Bind host (`app.py` entrypoint) |
| `PORT` | `5050` | Port (`app.py` entrypoint) |
| `CORS_ORIGINS` | `http://127.0.0.1:5050,http://localhost:5050` | Allowed CORS origin(s) |

---

## Staying Online on the Free Plan

Free hosting tiers (such as PythonAnywhere's free plan) require you to periodically sign in to their dashboard and click the **Extend** button on the Web tab, and they restrict background process pools and outbound SMTP email. ExamForge stays safe and maintenance-free without ever storing your host password or tokens:

1. **Use single-worker-safe parsing:** Set `PARSE_EXECUTOR=thread` (or `inline` for smaller PDFs) in `.env` on hosts that disallow `ProcessPoolExecutor`.
2. **Guard the 512 MB disk limit & offload images to Device Storage:** Keep `MAX_TOTAL_STORAGE_MB=450` and `BACKUP_RETENTION_DAYS=7`. After PDF parsing finishes, ExamForge downloads images into the student's browser IndexedDB and deletes staging files after acknowledgment (`Settings -> Device storage` also lets users move older server images to their device and export a streaming backup ZIP). The **Admin -> Storage** tab shows server disk usage and warns at 80%.
3. **Configure in-app Hosting Reminders:** Sign in as Admin and use the top **Hosting & Backups** card on the Dashboard (or **Admin -> Hosting & Backups**) to set your exact PythonAnywhere expiry date and Web tab URL.
4. **Add Calendar Reminders & Download Full Backups:** Click **Add to calendar** to download `examforge-hosting.ics` (expiry reminder with 1-day alarm + weekly backup + monthly disk check), and click **Download full backup** for a streamed ZIP containing a consistent SQLite snapshot, all `uploads/`, `manifest.json`, and `RESTORE.txt`.
5. **CLI Administration & Admin PIN:** Run `flask make-admin <user>`, `flask remove-admin <user>`, `flask hosting-status`, or `flask set-hosting ...` in a PythonAnywhere Bash console if needed.
6. **Admin PIN Setup & Recovery:** All `/api/admin/*` management actions require unlocking with the Admin PIN (4–12 characters, 6+ digits recommended). Set or replace your PIN interactively via:
   ```bash
   cd ~/examforge && source .venv/bin/activate && FLASK_APP=wsgi:app flask set-admin-pin
   ```
   If you forget your PIN, clear it from the PythonAnywhere Bash console with `cd ~/examforge && source .venv/bin/activate && FLASK_APP=wsgi:app flask clear-admin-pin` and then set a new PIN. Never put the Admin PIN in the repository or `.env`.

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

