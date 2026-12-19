#!/bin/bash
set -euo pipefail

# Finder launches Terminal with a smaller PATH than an interactive shell.
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
cd "$(dirname "$0")/.."
export ACADEMY_VERSION=v0.5.0-dev

trap 'printf "\n预览版更新失败，请保留上方错误信息。\n" >&2' ERR

printf '\n[1/4] 检查 Docker 和 npm\n'
docker info --format '{{.ServerVersion}}'
npm ping

printf '\n[2/4] 安装依赖并构建 Vue 前端\n'
cd frontend
npm install
npm run build
npm test
cd ..
node --test tests/frontend.test.cjs

printf '\n[3/4] 构建 v0.5.0-dev 镜像\n'
docker compose build academy media-worker

printf '\n[4/4] 更新容器并等待健康检查\n'
docker compose up -d --no-build --wait --wait-timeout 180
docker compose ps

port=$(docker compose port academy 8765 | tail -n 1)
port=${port##*:}
url="http://127.0.0.1:${port}/next/"
printf '\n重构预览版已启动：%s\n' "$url"
open "$url"
