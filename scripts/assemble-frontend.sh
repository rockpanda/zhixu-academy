#!/usr/bin/env bash
# Assemble academy PUBLIC dir (./dist) for legacy SPA or React build.
# Usage: ./scripts/assemble-frontend.sh [legacy|react]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MODE="${1:-legacy}"
cd "$ROOT"

case "$MODE" in
  legacy)
    echo "legacy: keep committed dist/ as PUBLIC (no React overlay)."
    echo "If you previously ran react assemble, restore with: git checkout -- dist/"
    ;;
  react)
    if [[ ! -d web/node_modules ]]; then
      (cd web && npm ci)
    fi
    (cd web && npm run build)
    # Preserve login SSR assets from the committed SPA tree, then overlay React.
    tmp="$(mktemp -d)"
    cp -a dist/style.css "$tmp/" 2>/dev/null || true
    cp -a dist/assets "$tmp/" 2>/dev/null || true
    rm -rf dist/*
    cp -a web/dist/. dist/
    if [[ -f "$tmp/style.css" ]]; then cp -a "$tmp/style.css" dist/style.css; fi
    if [[ -d "$tmp/assets" ]]; then
      mkdir -p dist/assets
      cp -a "$tmp/assets"/. dist/assets/
    fi
    rm -rf "$tmp"
    echo "react: web/dist overlaid onto dist/ (style.css + assets preserved for login)."
    ;;
  *)
    echo "usage: $0 [legacy|react]" >&2
    exit 2
    ;;
esac
