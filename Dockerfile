# syntax=docker/dockerfile:1
FROM python:3.12-slim-bookworm AS python-base

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HOME=/tmp
WORKDIR /app
ENV PYTHONPATH=/app/service ACADEMY_DATA=/data

# Keep Python packages independent of OS packages and application source.
FROM python-base AS python-deps
ARG TARGETARCH
COPY requirements-container.txt /tmp/requirements-container.txt
RUN --mount=type=cache,id=zhixu-pip-py312-${TARGETARCH},target=/root/.cache/pip \
    PIP_CACHE_DIR=/root/.cache/pip pip install --prefix=/opt/academy-deps \
      --requirement /tmp/requirements-container.txt

FROM python-base AS runtime-os
ARG TARGETARCH
RUN --mount=type=cache,id=zhixu-apt-bookworm-${TARGETARCH}-lists,target=/var/lib/apt/lists,sharing=locked \
    --mount=type=cache,id=zhixu-apt-bookworm-${TARGETARCH}-archives,target=/var/cache/apt,sharing=locked \
    rm -f /etc/apt/apt.conf.d/docker-clean \
 && apt-get update \
 && apt-get install -y --no-install-recommends poppler-utils ffmpeg libpq5

FROM runtime-os AS media-os
RUN --mount=type=cache,id=zhixu-apt-bookworm-${TARGETARCH}-lists,target=/var/lib/apt/lists,sharing=locked \
    --mount=type=cache,id=zhixu-apt-bookworm-${TARGETARCH}-archives,target=/var/cache/apt,sharing=locked \
    apt-get update \
 && apt-get install -y --no-install-recommends libreoffice-impress fonts-noto-cjk

FROM runtime-os AS academy
COPY --from=python-deps /opt/academy-deps/ /usr/local/
COPY --link service /app/service
COPY --link dist /app/dist
EXPOSE 8765
USER 1000:1000
CMD ["gunicorn", "--bind", "0.0.0.0:8765", "--workers", "1", "--threads", "8", "--timeout", "0", "--preload", "container_app:app"]

FROM media-os AS media-worker
COPY --from=python-deps /opt/academy-deps/ /usr/local/
COPY --link service /app/service
USER 1000:1000
CMD ["python", "service/worker.py", "/data"]
