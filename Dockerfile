FROM python:3.12-slim-bookworm AS runtime-deps

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HOME=/tmp
RUN apt-get update \
 && apt-get install -y --no-install-recommends poppler-utils ffmpeg libpq5 \
 && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir gunicorn==27.0.1 "psycopg[binary]==3.2.9"

WORKDIR /app
ENV PYTHONPATH=/app/service ACADEMY_DATA=/data
ENV DATABASE_URL=postgresql://zhixu:zhixu@postgres:5432/zhixu

FROM node:22-bookworm-slim AS frontend
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend /src/frontend
COPY dist /src/dist
RUN npm run build

FROM runtime-deps AS media-deps
RUN apt-get update \
 && apt-get install -y --no-install-recommends libreoffice-impress fonts-noto-cjk \
 && rm -rf /var/lib/apt/lists/*

FROM runtime-deps AS academy
COPY service /app/service
COPY --from=frontend /src/dist /app/dist
EXPOSE 8765
USER 1000:1000
CMD ["gunicorn", "--bind", "0.0.0.0:8765", "--workers", "1", "--threads", "8", "--timeout", "0", "--preload", "container_app:app"]

FROM media-deps AS media-worker
COPY service /app/service
USER 1000:1000
CMD ["python", "service/worker.py", "/data"]
