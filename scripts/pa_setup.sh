#!/usr/bin/env bash
# Idempotent first-time & re-run setup script for ExamForge on PythonAnywhere (Free Beginner tier).
# Usage: bash scripts/pa_setup.sh <admin_username> <repo_https_url> [www|eu] [pa_username]
set -euo pipefail

if [ "$#" -lt 2 ]; then
  echo "Usage: $0 <admin_username> <repo_https_url> [www|eu] [pa_username]" >&2
  exit 1
fi

ADMIN_USERNAME_ARG="$1"
REPO_URL="$2"
PA_SITE="${3:-${PA_SITE:-www}}"
PA_USER="${4:-${PA_USER:-$(whoami)}}"

PROJECT="${PROJECT_DIR:-$HOME/examforge}"
DATA="${DATA_DIR:-$HOME/examforge_data}"
VENV_DIR="${VENV_DIR:-$PROJECT/.venv}"

case "$PA_SITE" in
  eu|EU)
    PA_DASHBOARD_HOST="eu.pythonanywhere.com"
    PA_APP_HOST="${PA_USER}.eu.pythonanywhere.com"
    DEFAULT_WSGI="/var/www/${PA_USER}_eu_pythonanywhere_com_wsgi.py"
    ;;
  www|us|US|"")
    PA_DASHBOARD_HOST="www.pythonanywhere.com"
    PA_APP_HOST="${PA_USER}.pythonanywhere.com"
    DEFAULT_WSGI="/var/www/${PA_USER}_pythonanywhere_com_wsgi.py"
    ;;
  *)
    echo "Error: site must be 'www' or 'eu' (got '$PA_SITE')." >&2
    exit 1
    ;;
esac

WSGI_FILE="${WSGI_FILE_OVERRIDE:-$DEFAULT_WSGI}"

echo "==> Step 1: Clone or update repository at $PROJECT"
mkdir -p "$DATA"
if [ -d "$PROJECT/.git" ]; then
  git -C "$PROJECT" pull --ff-only
else
  git clone --depth 1 "$REPO_URL" "$PROJECT"
fi

echo "==> Step 2: Locate Python 3.13 or 3.12 and create virtualenv at $VENV_DIR"
PYTHON_BIN="${PYTHON_BIN_OVERRIDE:-}"
if [ -z "$PYTHON_BIN" ]; then
  for cand in python3.13 python3.12; do
    if command -v "$cand" >/dev/null 2>&1; then
      PYTHON_BIN="$(command -v "$cand")"
      break
    fi
  done
fi
if [ -z "$PYTHON_BIN" ]; then
  echo "Error: Python 3.12 or 3.13 is required on PythonAnywhere." >&2
  exit 1
fi
PY_VER="$("$PYTHON_BIN" --version 2>&1)"
echo "Using Python: $PYTHON_BIN ($PY_VER)"

if [ ! -d "$VENV_DIR" ]; then
  "$PYTHON_BIN" -m venv "$VENV_DIR"
fi
VENV_PY="$VENV_DIR/bin/python"
VENV_PIP="$VENV_DIR/bin/pip"

echo "==> Step 3: Install production dependencies (SQLite only; excluding psycopg2-binary)"
REQ_TMP="$(mktemp)"
trap 'rm -f "$REQ_TMP"' EXIT
grep -viE '^\s*psycopg2(-binary)?([=<>!~ ].*)?$' "$PROJECT/requirements.txt" > "$REQ_TMP"
"$VENV_PIP" install --no-cache-dir --upgrade pip
"$VENV_PIP" install --no-cache-dir -r "$REQ_TMP"
rm -rf "$HOME/.cache/pip"

echo "==> Step 4: Disk usage audit & quota computation"
HOME_USED_KB="$(du -sk "$HOME" 2>/dev/null | awk '{print $1}')"
HOME_USED_MB=$(( (HOME_USED_KB + 1023) / 1024 ))
VENV_DU="$(du -sh "$VENV_DIR" 2>/dev/null | awk '{print $1}')"
PROJ_DU="$(du -sh "$PROJECT" 2>/dev/null | awk '{print $1}')"
DATA_DU="$(du -sh "$DATA" 2>/dev/null | awk '{print $1}')"
HOME_DU="$(du -sh "$HOME" 2>/dev/null | awk '{print $1}')"

FREE_MB=$(( 512 - HOME_USED_MB - 80 ))
if [ "$FREE_MB" -lt 0 ]; then
  FREE_MB=0
fi
USER_QUOTA_MB=$(( FREE_MB / 3 ))
if [ "$USER_QUOTA_MB" -gt 150 ]; then
  USER_QUOTA_MB=150
fi
if [ "$USER_QUOTA_MB" -lt 5 ]; then
  USER_QUOTA_MB=5
fi
TOTAL_CAP_MB=$(( FREE_MB - 20 ))
if [ "$TOTAL_CAP_MB" -lt 10 ]; then
  TOTAL_CAP_MB=10
fi

echo "Disk report:"
echo "  Home (~):      $HOME_DU (${HOME_USED_MB} MB)"
echo "  Virtualenv:    $VENV_DU"
echo "  Project:       $PROJ_DU"
echo "  Data folder:   $DATA_DU"
echo "  Usable free:   ${FREE_MB} MB (512 MB - ${HOME_USED_MB} MB - 80 MB reserve)"
echo "  Per-user cap:  ${USER_QUOTA_MB} MB"
echo "  Total app cap: ${TOTAL_CAP_MB} MB"

if [ "$FREE_MB" -lt 120 ]; then
  echo "==================================================================" >&2
  echo "WARNING: Free disk space (${FREE_MB} MB) is under 120 MB!" >&2
  echo "==================================================================" >&2
fi

echo "==> Step 5: Create .env if missing"
ENV_FILE="$PROJECT/.env"
if [ ! -f "$ENV_FILE" ]; then
  GEN_SECRET="$("$VENV_PY" -c "import secrets; print(secrets.token_urlsafe(48))")"
  GEN_INVITE="$("$VENV_PY" -c "import secrets, string; chars = string.ascii_uppercase + string.digits; print('STUDY-' + ''.join(secrets.choice(chars) for _ in range(8)))")"
  umask 077
  cat > "$ENV_FILE" <<EOF
SECRET_KEY=$GEN_SECRET
INVITE_CODE=$GEN_INVITE
ADMIN_USERNAME=$ADMIN_USERNAME_ARG
PERSISTENT_DIR=$DATA
SESSION_COOKIE_SECURE=true
OCR_ENABLED=false
PARSE_EXECUTOR=thread
MAX_UPLOAD_MB=15
MAX_PDF_PAGES=120
BACKUP_RETENTION_DAYS=3
STORAGE_QUOTA_MB=$USER_QUOTA_MB
MAX_TOTAL_STORAGE_MB=$TOTAL_CAP_MB
SQLITE_JOURNAL_MODE=DELETE
CORS_ORIGINS=https://$PA_APP_HOST
EOF
  chmod 600 "$ENV_FILE"
  echo "Created $ENV_FILE (mode 600)."
  echo "INITIAL INVITE CODE (save this now, printed once): $GEN_INVITE"
else
  chmod 600 "$ENV_FILE"
  if ! grep -q '^SQLITE_JOURNAL_MODE=' "$ENV_FILE"; then
    echo 'SQLITE_JOURNAL_MODE=DELETE' >> "$ENV_FILE"
  fi
  echo "$ENV_FILE already exists; preserving existing secrets."
fi

echo "==> Step 6: Run database migrations & configure hosting reminder"
cd "$PROJECT"
export FLASK_APP=wsgi:app
"$VENV_PY" -m flask db upgrade
"$VENV_PY" -m flask set-hosting \
  --provider pythonanywhere \
  --extend-url "https://${PA_DASHBOARD_HOST}/user/${PA_USER}/webapps/"

echo "==> Step 7: Write WSGI file at $WSGI_FILE"
WSGI_DIR="$(dirname "$WSGI_FILE")"
if [ -d "$WSGI_DIR" ] && { [ -w "$WSGI_FILE" ] || { [ ! -e "$WSGI_FILE" ] && [ -w "$WSGI_DIR" ]; }; }; then
  cat > "$WSGI_FILE" <<EOF
import os
import sys

project_home = "$PROJECT"
if project_home not in sys.path:
    sys.path.insert(0, project_home)

from dotenv import load_dotenv
load_dotenv(os.path.join(project_home, ".env"))

from wsgi import application  # noqa: E402, F401
EOF
  echo "Wrote WSGI configuration to $WSGI_FILE"
else
  echo "Note: $WSGI_FILE is not writable yet. Create the Web app in the PythonAnywhere Web tab first, then re-run this script or paste the WSGI loader."
fi

echo "==> Setup complete! Python version: $PY_VER | Virtualenv: $VENV_DIR"
