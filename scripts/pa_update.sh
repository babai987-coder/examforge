#!/usr/bin/env bash
# Idempotent update script for ExamForge on PythonAnywhere.
# Usage: bash ~/examforge/scripts/pa_update.sh [www|eu] [pa_username]
set -euo pipefail

PA_SITE="${1:-${PA_SITE:-www}}"
PA_USER="${2:-${PA_USER:-$(whoami)}}"
PROJECT="${PROJECT_DIR:-$HOME/examforge}"
VENV_DIR="${VENV_DIR:-$PROJECT/.venv}"
VENV_PY="$VENV_DIR/bin/python"
VENV_PIP="$VENV_DIR/bin/pip"

case "$PA_SITE" in
  eu|EU)
    DEFAULT_WSGI="/var/www/${PA_USER}_eu_pythonanywhere_com_wsgi.py"
    ;;
  *)
    DEFAULT_WSGI="/var/www/${PA_USER}_pythonanywhere_com_wsgi.py"
    ;;
esac

if [ -n "${WSGI_FILE_OVERRIDE:-}" ]; then
  WSGI_FILE="$WSGI_FILE_OVERRIDE"
elif [ -f "/var/www/${PA_USER}_eu_pythonanywhere_com_wsgi.py" ]; then
  WSGI_FILE="/var/www/${PA_USER}_eu_pythonanywhere_com_wsgi.py"
else
  WSGI_FILE="$DEFAULT_WSGI"
fi

echo "==> Pulling latest commits (fast-forward only)"
git -C "$PROJECT" pull --ff-only

echo "==> Updating dependencies (excluding psycopg2-binary)"
REQ_TMP="$(mktemp)"
trap 'rm -f "$REQ_TMP"' EXIT
grep -viE '^\s*psycopg2(-binary)?([=<>!~ ].*)?$' "$PROJECT/requirements.txt" > "$REQ_TMP"
"$VENV_PIP" install --no-cache-dir -r "$REQ_TMP"
rm -rf "$HOME/.cache/pip"

echo "==> Applying database migrations"
cd "$PROJECT"
if [ -f "$PROJECT/.env" ] && ! grep -q '^SQLITE_JOURNAL_MODE=' "$PROJECT/.env"; then
  echo 'SQLITE_JOURNAL_MODE=DELETE' >> "$PROJECT/.env"
fi
export FLASK_APP=wsgi:app
"$VENV_PY" -m flask db upgrade

if [ -e "$WSGI_FILE" ] || [ -w "$(dirname "$WSGI_FILE")" ]; then
  touch "$WSGI_FILE"
  echo "==> Reload triggered via $WSGI_FILE"
else
  echo "Note: $WSGI_FILE not found; click Reload on the PythonAnywhere Web tab."
fi

NEW_SHA="$(git -C "$PROJECT" rev-parse --short HEAD)"
echo "==> Updated successfully to commit $NEW_SHA"
