FROM python:3.12-slim-bookworm AS runtime-deps

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HOME=/tmp
RUN apt-get update \
 && apt-get install -y --no-install-recommends poppler-utils ffmpeg libpq5 \
 && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir gunicorn==27.0.1 "psycopg[binary]==3.2.9"

WORKDIR /app
ENV PYTHONPATH=/app/service ACADEMY_DATA=/data
ENV DATABASE_URL=postgresql://zhixu:zhixu@postgres:5432/zhixu

FROM runtime-deps AS media-deps
RUN apt-get update \
 && apt-get install -y --no-install-recommends libreoffice-impress fonts-noto-cjk \
 && rm -rf /var/lib/apt/lists/*

# Vite + React frontend (TypeScript). Build always; academy stage chooses what to publish.
FROM node:22-bookworm-slim AS frontend
WORKDIR /src/web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM runtime-deps AS academy
# legacy (default): committed dist/ SPA + login CSS.
# react: overlay web build onto the same PUBLIC path; keep style.css and assets for login SSR.
ARG ACADEMY_UI=legacy
COPY service /app/service
COPY dist /app/dist
COPY --from=frontend /src/web/dist /tmp/react-dist
RUN if [ "$ACADEMY_UI" = "react" ]; then \
      mkdir -p /tmp/login-keep \
      && cp -a /app/dist/style.css /tmp/login-keep/ \
      && cp -a /app/dist/assets /tmp/login-keep/ \
      && rm -rf /app/dist/* \
      && cp -a /tmp/react-dist/. /app/dist/ \
      && cp -a /tmp/login-keep/style.css /app/dist/style.css \
      && cp -a /tmp/login-keep/assets /app/dist/assets \
      && rm -rf /tmp/login-keep; \
    fi \
 && rm -rf /tmp/react-dist
EXPOSE 8765
USER 1000:1000
CMD ["gunicorn", "--bind", "0.0.0.0:8765", "--workers", "1", "--threads", "8", "--timeout", "900", "--preload", "container_app:app"]

FROM media-deps AS media-worker
COPY service /app/service
USER 1000:1000
CMD ["python", "service/worker.py", "/data"]
