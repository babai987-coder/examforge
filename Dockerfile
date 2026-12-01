FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    tesseract-ocr \
    tesseract-ocr-eng \
    tesseract-ocr-hin \
    tesseract-ocr-tel \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV PERSISTENT_DIR=/data
RUN addgroup --system appuser && adduser --system --ingroup appuser appuser \
    && mkdir -p /data/uploads /data/cache /data/backups /data/logs \
    && chown -R appuser:appuser /app /data

USER appuser

EXPOSE 5050
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD curl -fsS http://localhost:5050/health || exit 1

CMD ["gunicorn", "wsgi:app", "--workers", "2", "--threads", "4", "--timeout", "120", "--bind", "0.0.0.0:5050"]
