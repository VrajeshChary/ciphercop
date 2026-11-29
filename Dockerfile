# Stage 1: Build React + TypeScript Frontend
FROM node:20-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Production Python 3.11-slim Runtime
FROM python:3.11-slim AS runtime
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    YOLO_CONFIG_DIR=/tmp/Ultralytics \
    GARUDASENSE_EVIDENCE_DIR=/data/evidence_storage \
    GARUDASENSE_DB_PATH=/data/garudasense.db

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

RUN addgroup --system garudasense \
    && adduser --system --ingroup garudasense --no-create-home garudasense

COPY requirements.txt ./
# This gateway runs PyTorch fallback on CPU. Install matching CPU wheels
# before resolving requirements.txt so CUDA runtime wheels are not pulled.
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch torchvision \
    && pip install --no-cache-dir -r requirements.txt

COPY backend/ ./backend/
COPY models/ ./models/
COPY yolov8n.pt ./
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

RUN for f in \
        /app/backend/media/surveillance_sample_1.mp4 \
        /app/backend/media/surveillance_sample_2.mp4 \
        /app/backend/media/VisDrone-val-uav0000086_00000_v.avi \
        /app/backend/media/VisDrone-val-uav0000339_00001_v.avi; do \
        test -s "$f" || { echo "Missing demo clip: $f" >&2; exit 1; }; \
    done \
    && mkdir -p /data/evidence_storage /app/backend/evidence_storage /app/backend/logs /app/backend/media/uploads \
    && chown -R garudasense:garudasense /data /app/backend/evidence_storage /app/backend/logs /app/backend/media/uploads

USER garudasense

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD python -c "import os, sys, urllib.request; r = urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"8000\")}/healthz', timeout=3); sys.exit(0 if r.status == 200 else 1)"

CMD ["sh", "-c", "exec python -m uvicorn backend.app:app --host 0.0.0.0 --port ${PORT:-8000}"]
