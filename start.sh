#!/usr/bin/env bash
set -euo pipefail

echo "==============================================================================="
echo "    GARUDASENSE: Edge Aerial AI, Crowd Physics & BSA-2023 Forensics"
echo "    Track 1: AI for Smart Public Safety - Team Hacksmiths United"
echo "==============================================================================="
echo " Launching GarudaSense Command Gateway:"
echo "  - Tactical Dashboard:   http://127.0.0.1:8000"
echo "  - Interactive API Docs: http://127.0.0.1:8000/docs"
echo "==============================================================================="

exec python3 -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
