#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

echo "============================================================"
echo "  GarudaSense - TGICCC Offline Command Console Launcher"
echo "  CipherCop 2026 Track 1 | Team Hacksmiths United"
echo "============================================================"

if [ -f ".venv/bin/activate" ]; then
  echo "[1/4] Activating local .venv..."
  # shellcheck disable=SC1091
  source ".venv/bin/activate"
else
  echo "[1/4] Using system Python..."
fi

if [ -f "scripts/preflight_tgiccc.py" ]; then
  echo "[2/4] Running TGICCC pre-flight verification..."
  python scripts/preflight_tgiccc.py
else
  echo "[2/4] Skipping pre-flight script (not found)."
fi

if ! python scripts/preflight_tgiccc.py --running; then
  echo "[3/4] Starting GarudaSense Command Gateway on http://127.0.0.1:8000 ..."
  python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000 &
  SERVER_PID=$!
  trap 'kill "$SERVER_PID" 2>/dev/null || true' EXIT
fi

echo "[4/4] Waiting for /healthz HTTP 200..."
READY=0
for _ in $(seq 1 30); do
  if python scripts/preflight_tgiccc.py --running; then
    READY=1
    break
  fi
  sleep 0.5
done

if [ "$READY" -ne 1 ]; then
  echo "[ERROR] Server did not respond on http://127.0.0.1:8000/healthz"
  exit 1
fi

echo "GarudaSense is LIVE at http://127.0.0.1:8000"
if command -v xdg-open >/dev/null 2>&1; then
  xdg-open "http://127.0.0.1:8000" >/dev/null 2>&1 || true
elif command -v open >/dev/null 2>&1; then
  open "http://127.0.0.1:8000" >/dev/null 2>&1 || true
fi

if [[ -n "${SERVER_PID:-}" ]]; then wait "$SERVER_PID"; fi
