#!/usr/bin/env bash
# Arranca la API local y la aplicación de escritorio ATLAS (Linux / macOS).
set -euo pipefail
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
cd "$RAIZ"

if [[ -x "$RAIZ/.venv/bin/python" ]]; then
  PY="$RAIZ/.venv/bin/python"
else
  PY="python3"
fi

"$PY" -m pip install -e ".[api,dev]" >/dev/null

if ! curl -sf "http://127.0.0.1:8765/api/health" >/dev/null 2>&1; then
  "$PY" -m atlas serve --host 127.0.0.1 --puerto 8765 &
  API_PID=$!
  trap 'kill "$API_PID" >/dev/null 2>&1 || true' EXIT
  for _ in $(seq 1 40); do
    curl -sf "http://127.0.0.1:8765/api/health" >/dev/null 2>&1 && break
    sleep 0.25
  done
fi

cd "$RAIZ/apps/atlas-desktop"
if [[ ! -d node_modules ]]; then
  npm install
fi

if command -v cargo >/dev/null 2>&1 && [[ "${ATLAS_TAURI:-1}" == "1" ]]; then
  npm run tauri dev
else
  echo "Tauri no disponible: abriendo Vite en http://127.0.0.1:1420"
  npm run dev -- --host 127.0.0.1 --port 1420
fi
